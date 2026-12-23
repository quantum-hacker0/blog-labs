<%@ Page Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="About.aspx.cs" Inherits="AboutPage" %>
<%@ Register TagPrefix="uc" TagName="Banner" Src="~/Controls/Banner.ascx" %>
<asp:Content ID="Content1" ContentPlaceHolderID="MainContent" runat="server">
  <h1><%= Format.Badge("about") %></h1>
  <p>APPWEB_MARKER_ABOUT</p>
  <asp:Label ID="lblAbout" runat="server" />
  <uc:Banner ID="banner" runat="server" Text="about-codebehind" />
</asp:Content>
