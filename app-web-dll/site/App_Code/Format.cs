using System;

public static class Format
{
    public static string Version { get { return "appweb-lab-1"; } }

    public static string Badge(string value)
    {
        return "[" + value.ToUpperInvariant() + "]";
    }
}
