# nemesiis

Lab notes and the marker-request generator for [CVE-2026-142748 (NemesIIS)](https://ahmedmemon.io/posts/nemesiis-cve-2026-142748/).

The original lab lived in `/tmp/nemesiis/clfs-kdnet-lab/vagrant/` and ran on a Windows Server 2025 VM with IIS and ASP.NET. The `/tmp` tree was lost on reboot; the libvirt domain and disk images still exist on the lab host:

| Artifact | Location | Size |
| --- | --- | ---: |
| libvirt domain `clfs_dbgee` (shut off) | `virsh -c qemu:///system` | — |
| current image | `/var/lib/libvirt/images/clfs_dbgee.img` | 13.8 GB |
| pre-December snapshot | `/var/lib/libvirt/images/clfs_dbgee.pre-dec` | 6.4 GB |
| Vagrant box image | `/var/lib/libvirt/images/clfs-lab-VAGRANTSLASH-dbgee_vagrant_box_image_0_1797123680_box.img` | 17.5 GB |

The VM XML description says `Source: /tmp/nemesiis/clfs-kdnet-lab/vagrant/Vagrantfile`. The Vagrant box metadata remains under `~/.vagrant.d/boxes/clfs-lab-VAGRANTSLASH-dbgee`.

## What is here

`poc.py` builds the decoded marker request from the post: the cookieless `/(X(A))/` token, the VB payload using U+201D and U+2028, the `.../` legacy traversal to the WinSxS `default.aspx` gadget, the `s` padding, and the `..?` / `\..` stale-pointer run. By default it prints the raw HTTP request; `--send HOST` sends it to an unpatched target and prints the response headers.

```bash
python3 poc.py
python3 poc.py --host 192.168.121.141 --send
```

The runner and reader requests from the post use the same path with smaller payloads; the post gives their VB snippets and describes the two-request command execution flow. They were not saved as standalone scripts before the `/tmp` tree was lost.

## Host states used in the post

| State | Response |
| --- | --- |
| Unpatched Server 2025 (`System.Web.dll` 4.8.9316.0), default config | 200, `X-NemesIIS: deadbeef` |
| Unpatched, `debug="true"` | 500, `BC30217` (`#ExternalChecksum` has three arguments) |
| Unpatched, `targetFramework="4.8"` | 404 (legacy path handling off) |
| Patched with KB5137282 (`System.Web.dll` 4.8.9366.0) | 400 Bad Request |
| Patched, `aspnet:UseLegacySuspiciousPhysicalPathCheck=true` | 404 parser error (missing `navigationBar.ascx`) |
| Patched, `aspnet:CookielessStrictMatchRemoval=false` | 400 Bad Request |
