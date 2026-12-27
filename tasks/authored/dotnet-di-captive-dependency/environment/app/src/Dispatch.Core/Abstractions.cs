namespace Dispatch.Core;

/// <summary>Process-wide order storage shared by every scope.</summary>
public interface IOrderRepository
{
    void Add(Order order);
    Order? Find(string id);
    IReadOnlyList<Order> All();
}

/// <summary>Places orders under the tenant of the request context it was built for.</summary>
public interface IOrderService
{
    Order Place(string id, decimal amount);
    Order? Get(string id);
    string Describe();
}

/// <summary>Runs request scopes and background pump batches.</summary>
public interface IDispatchRuntime
{
    T RunRequest<T>(string tenant, Func<IServiceProvider, T> handler);
    Task<int> RunPumpAsync(string tenant, int batches, CancellationToken cancellationToken);
}
