namespace Pipeline.Core;

/// <summary>One item read from the source.</summary>
public sealed record BatchItem(string Id, string Value);

/// <summary>One item after enrichment, ready to be written.</summary>
public sealed record EnrichedItem(string Id, string Value, string Tag);

/// <summary>Reads the batch items.</summary>
public interface IBatchSource
{
    Task<IReadOnlyList<BatchItem>> ReadAsync(CancellationToken cancellationToken);
}

/// <summary>Enriches one item.</summary>
public interface IEnricher
{
    Task<EnrichedItem> EnrichAsync(BatchItem item, CancellationToken cancellationToken);
}

/// <summary>Writes the enriched batch in one call.</summary>
public interface IBatchWriter
{
    Task WriteAsync(IReadOnlyList<EnrichedItem> items, CancellationToken cancellationToken);
}
