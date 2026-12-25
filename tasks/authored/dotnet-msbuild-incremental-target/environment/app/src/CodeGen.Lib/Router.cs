namespace CodeGen.Lib;

/// <summary>The compiled route table produced by GeneratedRoutes.</summary>
public static class Router
{
    public static IReadOnlyList<string> Routes => GeneratedRoutes.Names;
}
