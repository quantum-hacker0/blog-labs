#pragma checksum "C:\appweb-lab\site-debug\Controls\Banner.ascx.cs" "{8829d00f-11b8-4213-878b-770e8597ac16}" "98887B3B86955947BC54EC87512D2C53D5EEB5D6869DD2E1E4A3DC83FC72338B"

#line 1 "C:\appweb-lab\site-debug\Controls\Banner.ascx.cs"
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


#line default
#line hidden
