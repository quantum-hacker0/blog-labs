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
using System.Web.UI;
using System.Web.UI.WebControls;
using ASP;

[assembly: CompilationRelaxations(8)]
[assembly: RuntimeCompatibility(WrapNonExceptionThrows = true)]
[assembly: Debuggable(DebuggableAttribute.DebuggingModes.Default | DebuggableAttribute.DebuggingModes.DisableOptimizations | DebuggableAttribute.DebuggingModes.IgnoreSymbolStoreSequencePoints | DebuggableAttribute.DebuggingModes.EnableEditAndContinue)]
[assembly: GeneratedCode("ASP.NET", "4.0.30319.42000")]
[assembly: SecurityRules(SecurityRuleSet.Level2)]
[assembly: TargetFramework(".NETFramework,Version=v4.8")]
[assembly: AssemblyVersion("0.0.0.0")]
public class BannerControl : UserControl
{
	protected Label lbl;

	protected DefaultProfile Profile => (DefaultProfile)((Control)this).Context.Profile;

	protected HttpApplication ApplicationInstance => ((Control)this).Context.ApplicationInstance;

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
namespace ASP
{
	[CompilerGlobalScope]
	public class controls_banner_ascx : BannerControl
	{
		private static bool __initialized;

		[DebuggerNonUserCode]
		public controls_banner_ascx()
		{
			((TemplateControl)this).AppRelativeVirtualPath = "~/Controls/Banner.ascx";
			if (!__initialized)
			{
				__initialized = true;
			}
		}

		[DebuggerNonUserCode]
		private Label __BuildControllbl()
		{
			//IL_002e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0034: Expected O, but got Unknown
			//IL_0024: Unknown result type (might be due to invalid IL or missing references)
			//IL_002a: Expected O, but got Unknown
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			Label val = (lbl = ((webObjectActivator == null) ? new Label() : ((Label)HttpRuntime.WebObjectActivator.GetService(typeof(Label)))));
			((Control)val).ApplyStyleSheetSkin(((Control)this).Page);
			((Control)val).ID = "lbl";
			return val;
		}

		[DebuggerNonUserCode]
		private void __BuildControlTree(controls_banner_ascx __ctrl)
		{
			//IL_001a: Unknown result type (might be due to invalid IL or missing references)
			//IL_0024: Expected O, but got Unknown
			Label val = __BuildControllbl();
			((IParserAccessor)__ctrl).AddParsedSubObject((object)val);
			((Control)__ctrl).SetRenderMethodDelegate(new RenderMethod(__Render__control1));
		}

		private void __Render__control1(HtmlTextWriter __w, Control parameterContainer)
		{
			((TextWriter)(object)__w).Write("\n<div class=\"banner\">");
			((TextWriter)(object)__w).Write(Format.Badge(base.Text));
			((TextWriter)(object)__w).Write(": ");
			parameterContainer.Controls[0].RenderControl(__w);
			((TextWriter)(object)__w).Write("</div>\n");
		}

		[DebuggerNonUserCode]
		protected override void FrameworkInitialize()
		{
			((TemplateControl)this).FrameworkInitialize();
			__BuildControlTree(this);
		}
	}
}
namespace __ASP
{
	internal class FastObjectFactory_app_web_kqvvkjuu
	{
		private FastObjectFactory_app_web_kqvvkjuu()
		{
		}

		private static object Create_ASP_controls_banner_ascx()
		{
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			if (webObjectActivator != null)
			{
				return webObjectActivator.GetService(typeof(controls_banner_ascx));
			}
			return new controls_banner_ascx();
		}
	}
}
You are not using the latest version of the tool, please update.
Latest version is '11.3.0.10298' (yours is '9.1.0.7988')
