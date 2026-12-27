namespace Dispatch.Core;

/// <summary>Process-wide order storage shared by every request scope.</summary>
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
}
