<%@ Page Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="Products.aspx.cs" Inherits="ProductsPage" %>
<%@ Register TagPrefix="uc" TagName="Banner" Src="~/Controls/Banner.ascx" %>
<asp:Content ID="Content1" ContentPlaceHolderID="MainContent" runat="server">
  <h1><%= Format.Badge("products") %></h1>
  <p>APPWEB_MARKER_PRODUCTS</p>
  <asp:Label ID="lblProducts" runat="server" />
  <uc:Banner ID="banner" runat="server" Text="products-codebehind" />
</asp:Content>
