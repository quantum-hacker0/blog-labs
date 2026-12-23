<%@ Control Language="C#" AutoEventWireup="true" CodeFile="Banner.ascx.cs" Inherits="BannerControl" %>
<div class="banner"><%= Format.Badge(Text) %>: <asp:Label ID="lbl" runat="server" /></div>
