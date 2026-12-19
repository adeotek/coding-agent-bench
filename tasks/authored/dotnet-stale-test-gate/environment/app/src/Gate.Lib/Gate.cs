namespace Gate.Lib;

public static class Policy
{
    public static bool Allows(string role, string action)
    {
        var roleName = Normalize(role);
        var actionName = Normalize(action);
        return roleName switch
        {
            "admin" => true,
            "editor" => actionName is "read" or "write",
            "viewer" => actionName == "read",
            _ => false,
        };
    }

    public static int RetryBudget(int failures)
    {
        if (failures < 0)
        {
            return 0;
        }
        return Math.Max(0, 3 - failures);
    }

    public static string Normalize(string? name)
    {
        return (name ?? string.Empty).Trim().ToLowerInvariant();
    }
}
