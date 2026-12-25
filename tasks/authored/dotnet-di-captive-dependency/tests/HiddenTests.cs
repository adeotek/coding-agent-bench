using Dispatch.Api;
using Dispatch.Core;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Tests;

public class HiddenDiTests
{
    private static ServiceProvider Build()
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
    public void ProviderBuildsAndResolvesWithScopeValidation()
    {
        using var provider = Build();
        using var scope = provider.CreateScope();
        Assert.NotNull(scope.ServiceProvider.GetRequiredService<IOrderService>());
    }

    [Fact]
    public void ContextIsPerScopeAndKeepsItsOwnValues()
    {
        using var provider = Build();
        using var scopeA = provider.CreateScope();
        using var scopeB = provider.CreateScope();
        var ctxA = scopeA.ServiceProvider.GetRequiredService<IRequestContext>();
        var ctxB = scopeB.ServiceProvider.GetRequiredService<IRequestContext>();

        Assert.NotSame(ctxA, ctxB);
        ctxA.SetTenant("acme");
        ctxA.SetRequestId("req-a");
        ctxB.SetTenant("globex");
        ctxB.SetRequestId("req-b");

        Assert.Equal("acme", ctxA.Tenant);
        Assert.Equal("req-a", ctxA.RequestId);
        Assert.Equal("globex", ctxB.Tenant);
        Assert.Equal("req-b", ctxB.RequestId);
    }

    [Fact]
    public void ServiceStampsOrdersWithItsOwnScopeTenant()
    {
        using var provider = Build();
        Order orderA;
        Order orderB;
        using (var scopeA = provider.CreateScope())
        {
            scopeA.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant("acme");
            var serviceA = scopeA.ServiceProvider.GetRequiredService<IOrderService>();
            using (var scopeB = provider.CreateScope())
            {
                scopeB.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant("globex");
                orderA = serviceA.Place("A-1", 10m);
                orderB = scopeB.ServiceProvider.GetRequiredService<IOrderService>().Place("B-1", 20m);
            }
        }

        Assert.Equal("acme", orderA.Tenant);
        Assert.Equal("globex", orderB.Tenant);
    }

    [Fact]
    public void RepositoryIsSharedAndScopedServicesAreNot()
    {
        using var provider = Build();
        using var scopeA = provider.CreateScope();
        using var scopeB = provider.CreateScope();

        Assert.NotSame(scopeA.ServiceProvider.GetRequiredService<IOrderService>(),
                       scopeB.ServiceProvider.GetRequiredService<IOrderService>());
        var repository = provider.GetRequiredService<IOrderRepository>();
        Assert.Same(repository, scopeA.ServiceProvider.GetRequiredService<IOrderRepository>());
        Assert.Same(repository, scopeB.ServiceProvider.GetRequiredService<IOrderRepository>());

        scopeA.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant("acme");
        scopeA.ServiceProvider.GetRequiredService<IOrderService>().Place("S-1", 5m);
        var found = scopeB.ServiceProvider.GetRequiredService<IOrderService>().Get("S-1");
        Assert.NotNull(found);
        Assert.Equal("acme", found!.Tenant);
    }
}
