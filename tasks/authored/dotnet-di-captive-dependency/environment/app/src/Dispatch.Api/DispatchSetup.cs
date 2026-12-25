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
        services.AddSingleton<IRequestContext, RequestContext>();
        services.AddSingleton<IOrderRepository, InMemoryOrderRepository>();
        services.AddSingleton<IScopeAudit, ScopeAudit>();
        services.AddScoped<ITrackedResource, TrackedResource>();
        services.AddSingleton<IOrderService, OrderService>();
        services.AddSingleton<IDispatchRuntime, DispatchRuntime>();
        return services;
    }
}
