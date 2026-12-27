using Dispatch.Api;
using Dispatch.Core;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Tests;

public class HiddenDispatchTests
{
    private static ServiceProvider BuildValidated()
    {
        var services = new ServiceCollection();
        services.AddDispatch();
        return services.BuildServiceProvider(new ServiceProviderOptions
        {
            ValidateScopes = true,
            ValidateOnBuild = true,
        });
    }

    [Fact]
    public void ContainerBuildsWithScopeValidation()
    {
        using var provider = BuildValidated();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        var order = runtime.RunRequest("acme", sp => sp.GetRequiredService<IOrderService>().Place("V-1", 1m));
        Assert.Equal("acme", order.Tenant);
    }

    [Fact]
    public void RunRequestScopesAreDisposedAndIsolated()
    {
        using var provider = BuildValidated();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        var audit = provider.GetRequiredService<IScopeAudit>();

        var (ctxA, orderA) = runtime.RunRequest("acme", sp =>
            (sp.GetRequiredService<IRequestContext>(), sp.GetRequiredService<IOrderService>().Place("A-1", 10m)));
        Assert.Equal("acme", orderA.Tenant);
        var (ctxB, orderB) = runtime.RunRequest("globex", sp =>
            (sp.GetRequiredService<IRequestContext>(), sp.GetRequiredService<IOrderService>().Place("B-1", 20m)));
        Assert.Equal("globex", orderB.Tenant);
        Assert.NotSame(ctxA, ctxB);
        Assert.Equal(2, audit.Created);
        Assert.Equal(2, audit.Disposed);

        Assert.Throws<InvalidOperationException>(() => runtime.RunRequest<bool>("boom", sp =>
        {
            _ = sp.GetRequiredService<IOrderService>();
            throw new InvalidOperationException("boom");
        }));
        Assert.Equal(3, audit.Created);
        Assert.Equal(3, audit.Disposed);

        var next = runtime.RunRequest("after-boom", sp => sp.GetRequiredService<IOrderService>().Place("C-1", 3m));
        Assert.Equal("after-boom", next.Tenant);
        Assert.Equal(4, audit.Created);
        Assert.Equal(4, audit.Disposed);
    }

    [Fact]
    public async Task ConcurrentRequestsKeepTheirOwnTenant()
    {
        using var provider = BuildValidated();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        var audit = provider.GetRequiredService<IScopeAudit>();
        var repository = provider.GetRequiredService<IOrderRepository>();
        const int requests = 40;
        var tasks = new List<Task<(string Tenant, string Before, string After, string OrderTenant)>>();
        for (var i = 0; i < requests; i++)
        {
            var tenant = $"tenant-{i}";
            tasks.Add(Task.Run(() => runtime.RunRequest(tenant, sp =>
            {
                var context = sp.GetRequiredService<IRequestContext>();
                var service = sp.GetRequiredService<IOrderService>();
                var before = context.Tenant;
                Thread.Sleep(5);
                var after = context.Tenant;
                var order = service.Place($"C-{tenant}", 1m);
                return (tenant, before, after, order.Tenant);
            })));
        }

        foreach (var result in await Task.WhenAll(tasks))
        {
            Assert.Equal(result.Tenant, result.Before);
            Assert.Equal(result.Tenant, result.After);
            Assert.Equal(result.Tenant, result.OrderTenant);
        }
        Assert.Equal(requests, audit.Created);
        Assert.Equal(requests, audit.Disposed);
        Assert.Equal(requests, repository.All().Count);
    }

    [Fact]
    public async Task PumpUsesAScopePerBatchAndDisposesIt()
    {
        using var provider = BuildValidated();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        var audit = provider.GetRequiredService<IScopeAudit>();
        var repository = provider.GetRequiredService<IOrderRepository>();

        var total = await runtime.RunPumpAsync("system", 15, CancellationToken.None);

        Assert.Equal(15, total);
        Assert.Equal(15, audit.Created);
        Assert.Equal(15, audit.Disposed);
        for (var i = 0; i < 15; i++)
        {
            var order = repository.Find($"pump-{i}");
            Assert.NotNull(order);
            Assert.Equal("system", order!.Tenant);
        }

        using var cts = new CancellationTokenSource();
        cts.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => runtime.RunPumpAsync("system", 5, cts.Token));
        Assert.Equal(15, audit.Created);
        Assert.Equal(15, audit.Disposed);
    }

    [Fact]
    public void LifetimesMatchTheContract()
    {
        using var provider = BuildValidated();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        IRequestContext? ctx1 = null;
        IOrderService? svc1 = null;
        ITrackedResource? res1 = null;
        IOrderRepository? repo1 = null;
        var sameWithinScope = false;
        runtime.RunRequest("one", sp =>
        {
            ctx1 = sp.GetRequiredService<IRequestContext>();
            svc1 = sp.GetRequiredService<IOrderService>();
            res1 = sp.GetRequiredService<ITrackedResource>();
            repo1 = sp.GetRequiredService<IOrderRepository>();
            sameWithinScope = ReferenceEquals(res1, sp.GetRequiredService<ITrackedResource>());
            return 0;
        });
        Assert.True(sameWithinScope, "a scoped resource must be the same instance within one scope");

        IRequestContext? ctx2 = null;
        IOrderService? svc2 = null;
        ITrackedResource? res2 = null;
        IOrderRepository? repo2 = null;
        runtime.RunRequest("two", sp =>
        {
            ctx2 = sp.GetRequiredService<IRequestContext>();
            svc2 = sp.GetRequiredService<IOrderService>();
            res2 = sp.GetRequiredService<ITrackedResource>();
            repo2 = sp.GetRequiredService<IOrderRepository>();
            return 0;
        });

        Assert.NotSame(ctx1, ctx2);
        Assert.NotSame(svc1, svc2);
        Assert.NotSame(res1, res2);
        Assert.Same(repo1, repo2);
        Assert.Same(provider.GetRequiredService<IOrderRepository>(), repo1);
        Assert.Same(provider.GetRequiredService<IScopeAudit>(), provider.GetRequiredService<IScopeAudit>());
    }
}
