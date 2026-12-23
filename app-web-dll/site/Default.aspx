<%@ Page Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" %>
<%@ Register TagPrefix="uc" TagName="Banner" Src="~/Controls/Banner.ascx" %>
<asp:Content ID="Content1" ContentPlaceHolderID="MainContent" runat="server">
  <h1><%= Format.Badge("default") %></h1>
  <p>APPWEB_MARKER_DEFAULT</p>
  <uc:Banner ID="banner" runat="server" Text="default-inline" />
</asp:Content>
