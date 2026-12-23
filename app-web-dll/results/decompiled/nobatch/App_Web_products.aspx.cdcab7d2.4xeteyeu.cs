using System;
using System.CodeDom.Compiler;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Versioning;
using System.Security;
using System.Web;
using System.Web.Profile;
using System.Web.SessionState;
using System.Web.UI;
using System.Web.UI.WebControls;
using ASP;

[assembly: TargetFramework(".NETFramework,Version=v4.8")]
[assembly: CompilationRelaxations(8)]
[assembly: RuntimeCompatibility(WrapNonExceptionThrows = true)]
[assembly: GeneratedCode("ASP.NET", "4.0.30319.42000")]
[assembly: SecurityRules(SecurityRuleSet.Level2)]
[assembly: AssemblyVersion("0.0.0.0")]
public class ProductsPage : Page, IRequiresSessionState
{
	protected Label lblProducts;

	protected controls_banner_ascx banner;

	protected DefaultProfile Profile => (DefaultProfile)((Control)this).Context.Profile;

	protected HttpApplication ApplicationInstance => ((Control)this).Context.ApplicationInstance;

	protected void Page_Load(object sender, EventArgs e)
	{
		lblProducts.Text = "products-codebehind:" + Format.Badge("loaded");
	}
}
namespace ASP
{
	public class products_aspx : ProductsPage, IHttpHandler
	{
		private static bool __initialized;

		private static object __fileDependencies;

		[DebuggerNonUserCode]
		public products_aspx()
		{
			((TemplateControl)this).AppRelativeVirtualPath = "~/Products.aspx";
			if (!__initialized)
			{
				__fileDependencies = ((Page)this).GetWrappedFileDependencies(new string[6] { "~/Products.aspx", "~/Site.master", "~/Site.master.cs", "~/Products.aspx.cs", "~/Controls/Banner.ascx", "~/Controls/Banner.ascx.cs" });
				__initialized = true;
			}
		}

		[DebuggerNonUserCode]
		private Label __BuildControllblProducts()
		{
			//IL_0025: Unknown result type (might be due to invalid IL or missing references)
			//IL_002b: Expected O, but got Unknown
			//IL_001d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0023: Expected O, but got Unknown
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			Label val = (lblProducts = ((webObjectActivator == null) ? new Label() : ((Label)HttpRuntime.WebObjectActivator.GetService(typeof(Label)))));
			((Control)val).TemplateControl = (TemplateControl)(object)this;
			((Control)val).ApplyStyleSheetSkin((Page)(object)this);
			((Control)val).ID = "lblProducts";
			return val;
		}

		[DebuggerNonUserCode]
		private controls_banner_ascx __BuildControlbanner()
		{
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			controls_banner_ascx controls_banner_ascx2 = (banner = ((webObjectActivator == null) ? new controls_banner_ascx() : ((controls_banner_ascx)HttpRuntime.WebObjectActivator.GetService(typeof(controls_banner_ascx)))));
			((UserControl)controls_banner_ascx2).InitializeAsUserControl(((Control)this).Page);
			((Control)controls_banner_ascx2).ID = "banner";
			controls_banner_ascx2.Text = "products-codebehind";
			return controls_banner_ascx2;
		}

		[DebuggerNonUserCode]
		private void __BuildControlContent1(Control __ctrl)
		{
			//IL_0026: Unknown result type (might be due to invalid IL or missing references)
			//IL_0030: Expected O, but got Unknown
			Label val = __BuildControllblProducts();
			((IParserAccessor)__ctrl).AddParsedSubObject((object)val);
			controls_banner_ascx controls_banner_ascx2 = __BuildControlbanner();
			((IParserAccessor)__ctrl).AddParsedSubObject((object)controls_banner_ascx2);
			__ctrl.SetRenderMethodDelegate(new RenderMethod(__RenderContent1));
		}

		private void __RenderContent1(HtmlTextWriter __w, Control parameterContainer)
		{
			((TextWriter)(object)__w).Write("\n  <h1>");
			((TextWriter)(object)__w).Write(Format.Badge("products"));
			((TextWriter)(object)__w).Write("</h1>\n  <p>APPWEB_MARKER_PRODUCTS</p>\n  ");
			parameterContainer.Controls[0].RenderControl(__w);
			((TextWriter)(object)__w).Write("\n  ");
			parameterContainer.Controls[1].RenderControl(__w);
			((TextWriter)(object)__w).Write("\n");
		}

		[DebuggerNonUserCode]
		private void __BuildControlTree(products_aspx __ctrl)
		{
			//IL_001e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0028: Expected O, but got Unknown
			//IL_0023: Unknown result type (might be due to invalid IL or missing references)
			//IL_002d: Expected O, but got Unknown
			//IL_0035: Unknown result type (might be due to invalid IL or missing references)
			//IL_003f: Expected O, but got Unknown
			((Page)__ctrl).MasterPageFile = "~/Site.master";
			((Page)this).InitializeCulture();
			((Page)this).AddContentTemplate("MainContent", (ITemplate)new CompiledTemplateBuilder(new BuildTemplateMethod(__BuildControlContent1)));
			((IParserAccessor)__ctrl).AddParsedSubObject((object)new LiteralControl("\n"));
		}

		[DebuggerNonUserCode]
		protected override void FrameworkInitialize()
		{
			((Page)this).FrameworkInitialize();
			__BuildControlTree(this);
			((Page)this).AddWrappedFileDependencies(__fileDependencies);
			((Page)this).Request.ValidateInput();
		}

		[DebuggerNonUserCode]
		public override int GetTypeHashCode()
		{
			return 747982579;
		}

		[DebuggerNonUserCode]
		public override void ProcessRequest(HttpContext context)
		{
			((Page)this).ProcessRequest(context);
		}
	}
}
namespace __ASP
{
	internal class FastObjectFactory_app_web_products_aspx_cdcab7d2_4xeteyeu
	{
		private FastObjectFactory_app_web_products_aspx_cdcab7d2_4xeteyeu()
		{
		}

		private static object Create_ASP_products_aspx()
		{
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			if (webObjectActivator != null)
			{
				return webObjectActivator.GetService(typeof(products_aspx));
			}
			return new products_aspx();
		}
	}
}
You are not using the latest version of the tool, please update.
Latest version is '11.3.0.10298' (yours is '9.1.0.7988')
