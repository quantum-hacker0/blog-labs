using System;

public partial class BannerControl : System.Web.UI.UserControl
{
    public string Text { get; set; }

    public BannerControl()
    {
        Text = "banner";
    }

    protected void Page_Load(object sender, EventArgs e)
    {
        lbl.Text = Format.Version + ":" + Text;
    }
}
