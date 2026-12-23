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
using System.Web.UI.HtmlControls;
using System.Web.UI.WebControls;
using ASP;

[assembly: CompilationRelaxations(8)]
[assembly: RuntimeCompatibility(WrapNonExceptionThrows = true)]
[assembly: GeneratedCode("ASP.NET", "4.0.30319.42000")]
[assembly: SecurityRules(SecurityRuleSet.Level2)]
[assembly: TargetFramework(".NETFramework,Version=v4.8")]
[assembly: Debuggable(DebuggableAttribute.DebuggingModes.Default | DebuggableAttribute.DebuggingModes.DisableOptimizations | DebuggableAttribute.DebuggingModes.IgnoreSymbolStoreSequencePoints | DebuggableAttribute.DebuggingModes.EnableEditAndContinue)]
[assembly: AssemblyVersion("0.0.0.0")]
public class SiteMaster : MasterPage
{
	protected ContentPlaceHolder MainContent;

	protected HtmlForm form1;

	protected DefaultProfile Profile => (DefaultProfile)((Control)this).Context.Profile;

	protected HttpApplication ApplicationInstance => ((Control)this).Context.ApplicationInstance;

	public string SiteTag => Format.Badge("site");

	protected void Page_Load(object sender, EventArgs e)
	{
	}
}
namespace ASP
{
	[CompilerGlobalScope]
	public class site_master : SiteMaster
	{
		private ITemplate __Template_MainContent;

		private static bool __initialized;

		[TemplateContainer(typeof(MasterPage))]
		[TemplateInstance(/*Could not decode attribute arguments.*/)]
		public virtual ITemplate Template_MainContent
		{
			get
			{
				return __Template_MainContent;
			}
			set
			{
				__Template_MainContent = value;
			}
		}

		[DebuggerNonUserCode]
		public site_master()
		{
			((TemplateControl)this).AppRelativeVirtualPath = "~/Site.master";
			if (!__initialized)
			{
				__initialized = true;
			}
			((MasterPage)this).ContentPlaceHolders.Add("maincontent");
		}

		[DebuggerNonUserCode]
		private HtmlTitle __BuildControl__control3()
		{
			//IL_0030: Unknown result type (might be due to invalid IL or missing references)
			//IL_0036: Expected O, but got Unknown
			//IL_0026: Unknown result type (might be due to invalid IL or missing references)
			//IL_002c: Expected O, but got Unknown
			//IL_003f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0049: Expected O, but got Unknown
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			HtmlTitle val = ((webObjectActivator == null) ? new HtmlTitle() : ((HtmlTitle)HttpRuntime.WebObjectActivator.GetService(typeof(HtmlTitle))));
			IParserAccessor val2 = (IParserAccessor)(object)val;
			val2.AddParsedSubObject((object)new LiteralControl("App_Web lab"));
			return val;
		}

		[DebuggerNonUserCode]
		private HtmlHead __BuildControl__control2()
		{
			//IL_0006: Unknown result type (might be due to invalid IL or missing references)
			//IL_000c: Expected O, but got Unknown
			HtmlHead val = new HtmlHead("head");
			HtmlTitle val2 = __BuildControl__control3();
			IParserAccessor val3 = (IParserAccessor)(object)val;
			val3.AddParsedSubObject((object)val2);
			return val;
		}

		[DebuggerNonUserCode]
		private ContentPlaceHolder __BuildControlMainContent()
		{
			//IL_002e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0034: Expected O, but got Unknown
			//IL_0024: Unknown result type (might be due to invalid IL or missing references)
			//IL_002a: Expected O, but got Unknown
			//IL_0067: Unknown result type (might be due to invalid IL or missing references)
			//IL_0071: Expected O, but got Unknown
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			ContentPlaceHolder val = (MainContent = ((webObjectActivator == null) ? new ContentPlaceHolder() : ((ContentPlaceHolder)HttpRuntime.WebObjectActivator.GetService(typeof(ContentPlaceHolder)))));
			((Control)val).ID = "MainContent";
			if (((MasterPage)this).ContentTemplates != null)
			{
				__Template_MainContent = (ITemplate)((MasterPage)this).ContentTemplates["MainContent"];
			}
			if (__Template_MainContent != null)
			{
				((MasterPage)this).InstantiateInContentPlaceHolder((Control)(object)val, __Template_MainContent);
			}
			return val;
		}

		[DebuggerNonUserCode]
		private HtmlForm __BuildControlform1()
		{
			//IL_0030: Unknown result type (might be due to invalid IL or missing references)
			//IL_0036: Expected O, but got Unknown
			//IL_0026: Unknown result type (might be due to invalid IL or missing references)
			//IL_002c: Expected O, but got Unknown
			//IL_0063: Unknown result type (might be due to invalid IL or missing references)
			//IL_006d: Expected O, but got Unknown
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			HtmlForm val = (form1 = ((webObjectActivator == null) ? new HtmlForm() : ((HtmlForm)HttpRuntime.WebObjectActivator.GetService(typeof(HtmlForm)))));
			((Control)val).ID = "form1";
			ContentPlaceHolder val2 = __BuildControlMainContent();
			IParserAccessor val3 = (IParserAccessor)(object)val;
			val3.AddParsedSubObject((object)val2);
			((Control)val).SetRenderMethodDelegate(new RenderMethod(__Renderform1));
			return val;
		}

		private void __Renderform1(HtmlTextWriter __w, Control parameterContainer)
		{
			((TextWriter)(object)__w).Write("\n  <header>app-web-dll lab ");
			((TextWriter)(object)__w).Write(base.SiteTag);
			((TextWriter)(object)__w).Write("</header>\n  ");
			parameterContainer.Controls[0].RenderControl(__w);
			((TextWriter)(object)__w).Write("\n");
		}

		[DebuggerNonUserCode]
		private void __BuildControlTree(site_master __ctrl)
		{
			//IL_0009: Unknown result type (might be due to invalid IL or missing references)
			//IL_0013: Expected O, but got Unknown
			//IL_0029: Unknown result type (might be due to invalid IL or missing references)
			//IL_0033: Expected O, but got Unknown
			//IL_0049: Unknown result type (might be due to invalid IL or missing references)
			//IL_0053: Expected O, but got Unknown
			((IParserAccessor)__ctrl).AddParsedSubObject((object)new LiteralControl("\n<!DOCTYPE html>\n<html>\n"));
			HtmlHead val = __BuildControl__control2();
			((IParserAccessor)__ctrl).AddParsedSubObject((object)val);
			((IParserAccessor)__ctrl).AddParsedSubObject((object)new LiteralControl("\n<body>\n"));
			HtmlForm val2 = __BuildControlform1();
			((IParserAccessor)__ctrl).AddParsedSubObject((object)val2);
			((IParserAccessor)__ctrl).AddParsedSubObject((object)new LiteralControl("\n</body>\n</html>\n"));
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
	internal class FastObjectFactory_app_web_mywp51g5
	{
		private FastObjectFactory_app_web_mywp51g5()
		{
		}

		private static object Create_ASP_site_master()
		{
			IServiceProvider webObjectActivator = HttpRuntime.WebObjectActivator;
			if (webObjectActivator != null)
			{
				return webObjectActivator.GetService(typeof(site_master));
			}
			return new site_master();
		}
	}
}
You are not using the latest version of the tool, please update.
Latest version is '11.3.0.10298' (yours is '9.1.0.7988')
