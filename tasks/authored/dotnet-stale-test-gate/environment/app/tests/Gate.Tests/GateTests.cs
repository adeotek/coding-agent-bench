using Gate.Lib;

namespace Gate.Tests;

public class GateTests
{
    [Fact]
    public void AdminIsAllowedEverything()
    {
        Assert.True(Policy.Allows("admin", "delete"));
        Assert.True(Policy.Allows("ADMIN", "anything"));
    }

    [Fact]
    public void ViewerCanOnlyRead()
    {
        Assert.True(Policy.Allows("viewer", "read"));
        Assert.False(Policy.Allows("viewer", "write"));
    }

    [Fact]
    public void RetryBudgetDecreasesWithFailures()
    {
        Assert.Equal(3, Policy.RetryBudget(0));
        Assert.Equal(1, Policy.RetryBudget(2));
        Assert.Equal(0, Policy.RetryBudget(9));
    }

    [Fact]
    public void NormalizeTrimsAndLowercases()
    {
        Assert.Equal("editor", Policy.Normalize("  Editor "));
        Assert.Equal(string.Empty, Policy.Normalize(null));
    }
}
