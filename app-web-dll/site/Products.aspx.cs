using System;

public partial class ProductsPage : System.Web.UI.Page
{
    protected void Page_Load(object sender, EventArgs e)
    {
        lblProducts.Text = "products-codebehind:" + Format.Badge("loaded");
    }
}
