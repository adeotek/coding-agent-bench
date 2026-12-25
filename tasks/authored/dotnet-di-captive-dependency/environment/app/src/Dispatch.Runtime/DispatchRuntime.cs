using Dispatch.Core;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Runtime;

/// <summary>Runs request scopes and background pump batches.</summary>
public sealed class DispatchRuntime : IDispatchRuntime
{
    private readonly IServiceProvider _provider;

    public DispatchRuntime(IServiceProvider provider)
    {
        _provider = provider;
    }

    public T RunRequest<T>(string tenant, Func<IServiceProvider, T> handler)
    {
        var scope = _provider.CreateScope();
        scope.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant(tenant);
        return handler(scope.ServiceProvider);
    }

    public async Task<int> RunPumpAsync(string tenant, int batches, CancellationToken cancellationToken)
    {
        var context = _provider.GetRequiredService<IRequestContext>();
        context.SetTenant(tenant);
        var service = _provider.GetRequiredService<IOrderService>();
        var total = 0;
        for (var i = 0; i < batches; i++)
        {
            cancellationToken.ThrowIfCancellationRequested();
            service.Place($"pump-{i}", 1m);
            total++;
            await Task.Yield();
        }
        return total;
    }
}
