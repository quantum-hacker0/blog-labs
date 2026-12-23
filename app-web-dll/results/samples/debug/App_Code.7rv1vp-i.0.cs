#pragma checksum "C:\appweb-lab\site-debug\App_Code\Format.cs" "{8829d00f-11b8-4213-878b-770e8597ac16}" "6B73C07E372B480C33DBFA31BEC1DA18D4B1DBC5DA007D25035FC27401F2DED8"

#line 1 "C:\appweb-lab\site-debug\App_Code\Format.cs"
using System;

public static class Format
{
    public static string Version { get { return "appweb-lab-1"; } }

    public static string Badge(string value)
    {
        return "[" + value.ToUpperInvariant() + "]";
    }
}


#line default
#line hidden
