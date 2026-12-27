using Dispatch.Api;
using Dispatch.Core;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Tests;

public class ServiceTests
{
    private static ServiceProvider BuildProvider() =>
        new ServiceCollection().AddDispatch().BuildServiceProvider();

    [Fact]
    public void RequestStampsOrderWithTenant()
    {
        using var provider = BuildProvider();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        var order = runtime.RunRequest("acme", sp =>
            sp.GetRequiredService<IOrderService>().Place("A-1", 12.50m));
        Assert.Equal("A-1", order.Id);
        Assert.Equal("acme", order.Tenant);
        Assert.Equal(12.50m, order.Amount);
        Assert.NotNull(provider.GetRequiredService<IOrderRepository>().Find("A-1"));
    }

    [Fact]
    public void HandlerSeesRequestContextTenant()
    {
        using var provider = BuildProvider();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        var (tenant, describe) = runtime.RunRequest("solo", sp =>
        {
            var context = sp.GetRequiredService<IRequestContext>();
            context.SetRequestId("req-1");
            return (context.Tenant, sp.GetRequiredService<IOrderService>().Describe());
        });
        Assert.Equal("solo", tenant);
        Assert.Contains("solo", describe);
    }

    [Fact]
    public async Task PumpPlacesOrders()
    {
        using var provider = BuildProvider();
        var runtime = provider.GetRequiredService<IDispatchRuntime>();
        var total = await runtime.RunPumpAsync("sys", 3, CancellationToken.None);
        Assert.Equal(3, total);
        var repository = provider.GetRequiredService<IOrderRepository>();
        for (var i = 0; i < 3; i++)
        {
            var order = repository.Find($"pump-{i}");
            Assert.NotNull(order);
            Assert.Equal("sys", order!.Tenant);
        }
    }

    [Fact]
    public void RepositoryIsReachable()
    {
        using var provider = BuildProvider();
        var repository = provider.GetRequiredService<IOrderRepository>();
        repository.Add(new Order("R-1", "tenant", 1m));
        Assert.NotNull(repository.Find("R-1"));
    }
}
