using Reports;

namespace Reports.Tests;

public class SummaryTests
{
    [Fact]
    public void FormatsPositiveAmount()
    {
        Assert.Equal("1,234 ($1,234.00)", Summary.Format(1234m));
    }

    [Fact]
    public void FormatsPositiveFixedText()
    {
        Assert.Equal("1234.50", Summary.FixedText(1234.5m));
    }

    [Fact]
    public void ParsesPositiveAmount()
    {
        Assert.True(Summary.TryParse("1,234.50", out var amount));
        Assert.Equal(1234.50m, amount);
    }

    [Fact]
    public void RejectsNonNumericText()
    {
        Assert.False(Summary.TryParse("not a number", out _));
    }
}
