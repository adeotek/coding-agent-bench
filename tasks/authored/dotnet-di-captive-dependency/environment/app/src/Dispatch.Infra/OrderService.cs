using Dispatch.Core;

namespace Dispatch.Infra;

/// <summary>
/// Places orders under the tenant of the request context it was built for. It must be
/// resolved once per scope so it captures that scope's context and tracked resource.
/// </summary>
public sealed class OrderService : IOrderService
{
    private readonly IRequestContext _context;
    private readonly IOrderRepository _repository;
    private readonly ITrackedResource _resource;

    public OrderService(IRequestContext context, IOrderRepository repository, ITrackedResource resource)
    {
        _context = context;
        _repository = repository;
        _resource = resource;
    }

    public Order Place(string id, decimal amount)
    {
        var order = new Order(id, _context.Tenant, amount);
        _repository.Add(order);
        return order;
    }

    public Order? Get(string id) => _repository.Find(id);

    public string Describe() => $"{_resource.Name}:{_context.Tenant}";
}
