using Dispatch.Core;

namespace Dispatch.Infra;

/// <summary>Process-wide counters of created and disposed tracked resources.</summary>
public sealed class ScopeAudit : IScopeAudit
{
    private int _created;
    private int _disposed;

    public int Created => Volatile.Read(ref _created);
    public int Disposed => Volatile.Read(ref _disposed);

    public void RecordCreated() => Interlocked.Increment(ref _created);

    public void RecordDisposed() => Interlocked.Increment(ref _disposed);
}
