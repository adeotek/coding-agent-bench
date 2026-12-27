using Dispatch.Core;

namespace Dispatch.Infra;

/// <summary>A scoped disposable resource; creation and disposal are recorded in the audit.</summary>
public sealed class TrackedResource : ITrackedResource
{
    private readonly IScopeAudit _audit;

    public TrackedResource(IScopeAudit audit)
    {
        _audit = audit;
        _audit.RecordCreated();
    }

    public string Name => "tracked";

    public void Dispose() => _audit.RecordDisposed();
}
