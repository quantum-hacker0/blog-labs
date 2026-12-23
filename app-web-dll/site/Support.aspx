<%@ Page Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" %>
<%@ Register TagPrefix="uc" TagName="Banner" Src="~/Controls/Banner.ascx" %>
<asp:Content ID="Content1" ContentPlaceHolderID="MainContent" runat="server">
  <h1><%= Format.Badge("support") %></h1>
  <p>APPWEB_MARKER_SUPPORT</p>
  <uc:Banner ID="banner" runat="server" Text="support-inline" />
</asp:Content>
