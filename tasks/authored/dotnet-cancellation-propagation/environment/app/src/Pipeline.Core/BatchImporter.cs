namespace Pipeline.Core;

/// <summary>Reads a batch from a source, enriches every item, then writes the batch.</summary>
public sealed class BatchImporter
{
    private readonly IBatchSource _source;
    private readonly IEnricher _enricher;
    private readonly IBatchWriter _writer;

    public BatchImporter(IBatchSource source, IEnricher enricher, IBatchWriter writer)
    {
        _source = source;
        _enricher = enricher;
        _writer = writer;
    }

    /// <summary>Imports one batch and returns the number of enriched items written.</summary>
    public async Task<int> ImportAsync(CancellationToken cancellationToken = default)
    {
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
