#!/bin/bash
set -euo pipefail

# Scope the per-request services, keep the repository/audit/runtime as singletons,
# and make the runtime create (and always dispose) one DI scope per request and per
# pump batch through the scope factory.
cat > /app/dispatch/src/Dispatch.Api/DispatchSetup.cs <<'EOF'
using Dispatch.Core;
using Dispatch.Infra;
using Dispatch.Runtime;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Api;

/// <summary>Composition root of the dispatch service.</summary>
public static class DispatchSetup
{
    /// <summary>Registers the dispatch services.</summary>
    public static IServiceCollection AddDispatch(this IServiceCollection services)
    {
        services.AddScoped<IRequestContext, RequestContext>();
        services.AddSingleton<IOrderRepository, InMemoryOrderRepository>();
        services.AddSingleton<IScopeAudit, ScopeAudit>();
        services.AddScoped<ITrackedResource, TrackedResource>();
        services.AddScoped<IOrderService, OrderService>();
        services.AddSingleton<IDispatchRuntime, DispatchRuntime>();
        return services;
    }
}
EOF

cat > /app/dispatch/src/Dispatch.Runtime/DispatchRuntime.cs <<'EOF'
using Dispatch.Core;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Runtime;

/// <summary>Runs request scopes and background pump batches.</summary>
public sealed class DispatchRuntime : IDispatchRuntime
{
    private readonly IServiceScopeFactory _scopeFactory;

    public DispatchRuntime(IServiceScopeFactory scopeFactory)
    {
        _scopeFactory = scopeFactory;
    }

    public T RunRequest<T>(string tenant, Func<IServiceProvider, T> handler)
    {
        using var scope = _scopeFactory.CreateScope();
        scope.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant(tenant);
        return handler(scope.ServiceProvider);
    }

    public async Task<int> RunPumpAsync(string tenant, int batches, CancellationToken cancellationToken)
    {
        var total = 0;
        for (var i = 0; i < batches; i++)
        {
            cancellationToken.ThrowIfCancellationRequested();
            using var scope = _scopeFactory.CreateScope();
            scope.ServiceProvider.GetRequiredService<IRequestContext>().SetTenant(tenant);
            var service = scope.ServiceProvider.GetRequiredService<IOrderService>();
            service.Place($"pump-{i}", 1m);
            total++;
            await Task.Yield();
        }
        return total;
    }
}
EOF

cd /app/dispatch
dotnet test tests/Dispatch.Tests/Dispatch.Tests.csproj -c Release --no-restore --nologo
