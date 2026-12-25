namespace Dispatch.Core;

/// <summary>The per-request context: request id and tenant.</summary>
public interface IRequestContext
{
    string RequestId { get; }
    string Tenant { get; }
    void SetRequestId(string id);
    void SetTenant(string tenant);
}

/// <summary>A mutable request context; one instance per request scope.</summary>
public sealed class RequestContext : IRequestContext
{
    public string RequestId { get; private set; } = string.Empty;
    public string Tenant { get; private set; } = string.Empty;

    public void SetRequestId(string id) => RequestId = id;

    public void SetTenant(string tenant) => Tenant = tenant;
}

/// <summary>An order stamped with the tenant that created it.</summary>
public sealed record Order(string Id, string Tenant, decimal Amount);

/// <summary>Counts created and disposed tracked resources.</summary>
public interface IScopeAudit
{
    int Created { get; }
    int Disposed { get; }
    void RecordCreated();
    void RecordDisposed();
}

/// <summary>A scoped disposable resource used to observe scope lifetimes.</summary>
public interface ITrackedResource : IDisposable
{
    string Name { get; }
}
