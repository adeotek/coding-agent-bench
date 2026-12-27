using Dispatch.Api;
using Dispatch.Core;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Tests;

public class ServiceTests
{
    private static ServiceProvider BuildProvider() =>
        new ServiceCollection().AddDispatch().BuildServiceProvider();

    [Fact]
    public void ServiceStampsOrdersWithTheRequestTenant()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();
        scope.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant("acme");
        var service = scope.ServiceProvider.GetRequiredService<IOrderService>();

        var order = service.Place("A-1", 12.50m);

        Assert.Equal("A-1", order.Id);
        Assert.Equal("acme", order.Tenant);
        Assert.Equal(12.50m, order.Amount);
    }

    [Fact]
    public void ServiceFindsOrdersItPlaced()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();
        scope.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant("acme");
        var service = scope.ServiceProvider.GetRequiredService<IOrderService>();

        service.Place("A-2", 3m);

        var found = service.Get("A-2");
        Assert.NotNull(found);
        Assert.Equal(3m, found!.Amount);
    }

    [Fact]
    public void ContextInstanceIsStableWithinAScope()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        var first = scope.ServiceProvider.GetRequiredService<IRequestContext>();
        var second = scope.ServiceProvider.GetRequiredService<IRequestContext>();

        Assert.Same(first, second);
    }

    [Fact]
    public void RepositoryIsReachable()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();
        var repository = scope.ServiceProvider.GetRequiredService<IOrderRepository>();

        repository.Add(new Order("R-1", "tenant", 1m));

        Assert.NotNull(repository.Find("R-1"));
    }
}
