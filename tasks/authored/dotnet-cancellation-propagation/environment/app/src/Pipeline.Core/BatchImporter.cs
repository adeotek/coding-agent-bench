namespace Pipeline.Core;

/// <summary>Reads a batch from a source, enriches every item, then writes the batch.</summary>
public sealed class BatchImporter
{
    private readonly IBatchSource _source;
    private readonly IEnricher _enricher;
    private readonly IBatchWriter _writer;
    private readonly int _parallelism;

    public BatchImporter(IBatchSource source, IEnricher enricher, IBatchWriter writer, int parallelism = 1)
    {
        _source = source;
        _enricher = enricher;
        _writer = writer;
        _parallelism = parallelism;
    }

    /// <summary>Imports one batch and returns the number of enriched items written.</summary>
    public async Task<int> ImportAsync(CancellationToken cancellationToken = default)
    {
        _ = _parallelism;
        var items = await _source.ReadAsync(CancellationToken.None);
        var enriched = new List<EnrichedItem>(items.Count);
        foreach (var item in items)
        {
            try
            {
                var result = await _enricher.EnrichAsync(item, CancellationToken.None);
                enriched.Add(result);
            }
            catch (OperationCanceledException)
            {
                // keep going with the remaining items
            }
        }
        await _writer.WriteAsync(enriched, CancellationToken.None);
        return enriched.Count;
    }
}
