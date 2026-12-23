#pragma checksum "C:\appweb-lab\site-debug\About.aspx.cs" "{8829d00f-11b8-4213-878b-770e8597ac16}" "0E4F669012ABC79E3656FC52DAEF79C117AE07C8E796E3426C92A061D81E3D1A"

#line 1 "C:\appweb-lab\site-debug\About.aspx.cs"
using System;

public partial class AboutPage : System.Web.UI.Page
{
    protected void Page_Load(object sender, EventArgs e)
    {
        lblAbout.Text = "about-codebehind:" + Format.Badge("loaded");
    }

    public string PageSecret()
    {
        return "APPWEB_SECRET_ABOUT";
    }
}


#line default
#line hidden
