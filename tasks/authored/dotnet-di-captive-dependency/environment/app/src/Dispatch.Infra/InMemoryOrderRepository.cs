using Dispatch.Core;

namespace Dispatch.Infra;

/// <summary>In-memory order repository; registered as a singleton.</summary>
public sealed class InMemoryOrderRepository : IOrderRepository
{
    private readonly Dictionary<string, Order> _orders = new(StringComparer.Ordinal);
    private readonly object _gate = new();

    public void Add(Order order)
    {
        ArgumentNullException.ThrowIfNull(order);
        lock (_gate)
        {
            _orders[order.Id] = order;
        }
    }

    public Order? Find(string id)
    {
        lock (_gate)
        {
            return _orders.TryGetValue(id, out var order) ? order : null;
        }
    }

    public IReadOnlyList<Order> All()
    {
        lock (_gate)
        {
            return _orders.Values.ToList();
        }
    }
}
