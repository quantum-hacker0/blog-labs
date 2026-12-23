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
