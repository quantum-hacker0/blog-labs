using System;

public partial class SiteMaster : System.Web.UI.MasterPage
{
    public string SiteTag { get { return Format.Badge("site"); } }

    protected void Page_Load(object sender, EventArgs e)
    {
        // APPWEB_MARKER_MASTER
    }
}
