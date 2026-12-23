# app-web-dll

Measured look at ASP.NET Web Site dynamic compilation and the `App_Web_*.dll`
assemblies it leaves behind. Companion to
[the App_Web DLL post](https://ahmedmemon.io/posts/app-web-dll-aspnet-generated-assembly/).

The lab builds one small ASP.NET Web Site, runs it under four compilation
modes on IIS, collects the generated assemblies and mapping files, and
decompiles the assemblies to see what source-level material they contain.

## Sample site

`site/` is a Web Site project (not a Web Application project, so it has no
`.csproj` and no `bin/`):

- `Default.aspx`, `About.aspx`, `Contact.aspx`, `Products.aspx`,
  `Support.aspx` — pages that use `Site.master`, register `Controls/Banner.ascx`,
  and call `App_Code/Format.cs`.
- `About.aspx.cs` and `Products.aspx.cs` — code-behind files; `AboutPage`
  has a `PageSecret()` method returning `APPWEB_SECRET_ABOUT`.
- Each page prints an `APPWEB_MARKER_<PAGE>` literal from its markup, so
  decompiled output can be checked against the original page.
- `Site.master` / `Site.master.cs` and `Controls/Banner.ascx` /
  `Banner.ascx.cs` are shared markup compiled alongside the pages.

The four variants are copies of `site/` with different `Web.config` or
precompilation:

| Variant | How it was produced | Effective setting |
| --- | --- | --- |
| `batch` | copy of `site/`, IIS app `/appweb-batch` | `debug="false" batch="true"` |
| `nobatch` | copy with `batch="false"` | `debug="false" batch="false"` |
| `debug` | copy with `debug="true"` | `debug="true" batch="true"` |
| `pre` | `aspnet_compiler -p site-batch -v /appweb-pre site-pre` | precompiled, `updatable="false"` |

## Environment used for `results/`

- Windows Server 2025 Standard Evaluation, build 10.0.26100.32230, libvirt
  domain `clfs_dbgee`
- IIS 10, ASP.NET 4.8; `aspnet_compiler.exe` version 4.8.9032.0
- Four IIS applications under Default Web Site (`/appweb-batch`,
  `/appweb-nobatch`, `/appweb-debug`, `/appweb-pre`)
- Requests made with PowerShell `Invoke-WebRequest` and `Stopwatch` from the
  same VM. For each variant the application was reset by touching `Web.config`
  and the first request to each of the five pages was recorded in order
  `Default, About, Contact, Products, Support`, followed by five warm requests
  to `Default.aspx`.
- Assembly inspection: `inspect/` (C# / .NET 9, `System.Reflection.Metadata`
  and `System.Reflection.PortableExecutable`), decompilation: `ilspycmd`
  9.1.0.7988 (`DOTNET_ROLL_FORWARD=Major`)

Timings are a single run on one VM with the default application pool. They
show the shape of first-request compilation cost, not a statistically robust
benchmark; the warm numbers and cold ordering were stable across manual
reruns, the cold `Default.aspx` value includes application-pool start.

## Reproduce

1. On Windows with IIS and ASP.NET 4.8, copy `site/` into four directories
   (`site-batch`, `site-nobatch`, `site-debug`, `site-pre-source`), edit the
   `compilation` element in each `Web.config` as listed above, and run:

   ```powershell
   C:\Windows\Microsoft.NET\Framework64\v4.0.30319\aspnet_compiler.exe `
     -p C:\appweb-lab\site-batch -v /appweb-pre C:\appweb-lab\site-pre
   ```

2. Create IIS applications `/appweb-batch`, `/appweb-nobatch`,
   `/appweb-debug` pointing at the source directories and `/appweb-pre`
   pointing at `site-pre`. Give the app pool read access to the sites and
   write access to `Temporary ASP.NET Files` (the default `IIS_IUSRS`
   permissions were sufficient here after adding the applications).
3. Request the pages in each variant and record cold and warm timings into
   `results/requests.json`.
4. Copy the generated assemblies, `.compiled` files, `.pdb` and debug `.cs`
   files from `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\Temporary ASP.NET Files\<app>\`
   (and `site-pre\bin` for the precompiled variant) into
   `results/samples/<variant>/`. `results/samples.zip` is the exact archive
   collected from the VM.
5. Analyze locally:

   ```bash
   python3 analyze.py
   ```

   This runs the C# inspector over every DLL, parses the `.compiled` files,
   decompiles every `App_Web_*.dll` with `ilspycmd` into
   `results/decompiled/<variant>/`, and writes `results/results.json` and
   `results/summary.txt`.

## Results

### Generated artifacts and cold/warm requests

| Variant | `App_Web_*.dll` | App_Web bytes | `App_Code*.dll` | PDBs | Generated `.cs` | Mapped virtual paths | Cold `Default.aspx` ms | Cold other 4 pages total ms | Warm `Default.aspx` median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| batch | 3 | 24,576 | 1 (3,584 B) | 0 | 0 | 7 | 1216.19 | 23.33 | 2.25 |
| nobatch | 7 | 47,616 | 1 (3,584 B) | 0 | 0 | 7 | 618.33 | 570.01 | 1.25 |
| debug | 3 | 27,648 | 1 (4,096 B) | 4 | 16 (89,090 B) | 7 | 679.34 | 21.96 | 2.86 |
| pre | 3 | 24,576 | 1 (3,584 B) | 0 | 0 | 7 | 203.50 | 27.53 | 1.32 |

"Cold other 4 pages total" is the sum of the first request to `About.aspx`,
`Contact.aspx`, `Products.aspx` and `Support.aspx` after `Default.aspx`.
With `batch="true"` the first page request compiles all five pages into one
assembly, so the other four cost 3.32–9.31 ms; with `batch="false"` each
page compiles on its own first request and costs 138.90–148.56 ms.

### What `.compiled` maps

Each `<page>.compiled` file is XML that maps a virtual path to the assembly
and generated type that serve it. For `batch`:

```xml
<preserve resultType="3" virtualPath="/appweb-batch/About.aspx" ...
           assembly="App_Web_qgrxw0mk" type="ASP.about_aspx">
  <filedeps>
    <filedep name="/appweb-batch/About.aspx" />
    <filedep name="/appweb-batch/About.aspx.cs" />
    <filedep name="/appweb-batch/Controls/Banner.ascx" />
    ...
```

The mapping for all four variants (from `results/summary.txt`):

- `batch`: one assembly, `App_Web_qgrxw0mk` (11,776 B, 8 types, 66 methods),
  serves `About.aspx`, `Contact.aspx`, `Default.aspx`, `Products.aspx`,
  `Support.aspx`. `App_Web_mzetuyyx` (5,632 B) serves `Banner.ascx`;
  `App_Web_vv4vcy1c` (7,168 B) serves `Site.master`. `App_Code.bgkfe7sz`
  (3,584 B) holds `Format`.
- `nobatch`: seven assemblies, one per page/control/master, with descriptive
  names such as `App_Web_about.aspx.cdcab7d2.ru96uolb.dll` (7,168 B) and
  `App_Web_site.master.cdcab7d2.i_1lafgb.dll` (7,168 B). `App_Code.lxssiedw`
  (3,584 B) is still separate.
- `debug`: same grouping as `batch` (`App_Web_4pj0igzk` 13,312 B + 50,688 B
  PDB, `App_Web_kqvvkjuu` 6,656 B + 19,968 B PDB, `App_Web_mywp51g5`
  7,680 B + 19,968 B PDB, `App_Code.7rv1vp-i` 4,096 B + 11,776 B PDB) plus
  16 generated `.cs` files (89,090 B) whose `#line` directives point at
  `C:\appweb-lab\site-debug\*.aspx` and the framework `web.config`.
- `pre`: three assemblies in `site-pre\bin` with random names
  (`App_Web_2vxlemtm` 11,776 B serves the five pages, `App_Web_i15r34bb`
  5,632 B serves `Banner.ascx`, `App_Web_cugcaqd5` 7,168 B serves
  `Site.master`), a plain `App_Code.dll` (3,584 B), `.compiled` files in
  `bin`, and 86-byte marker `.aspx` files. `PrecompiledApp.config` says
  `<precompiledApp version="2" updatable="false"/>`.

No assembly contained embedded resources (`resources: []`) and every
`App_Web_*` assembly references `System.Web 4.0.0.0`, `mscorlib 4.0.0.0`,
`System 4.0.0.0`, the matching `App_Code*` assembly, and (when needed) the
master/control assembly.

### Decompilation

`ilspycmd` recovered the original page classes, code-behind methods and
inline markup literals from every assembly. For `batch`, decompiling just
`App_Web_qgrxw0mk.dll` gives 600 lines with 8 classes and all five page
markers plus the code-behind secret:

- `AppRelativeVirtualPath = "~/About.aspx"` … `~/Support.aspx` (5 pages)
- `ProductsPage`, `AboutPage` (including `PageSecret()` returning
  `"APPWEB_SECRET_ABOUT"`)
- `APPWEB_MARKER_ABOUT`, `APPWEB_MARKER_CONTACT`, `APPWEB_MARKER_DEFAULT`,
  `APPWEB_MARKER_PRODUCTS`, `APPWEB_MARKER_SUPPORT`

Per-assembly decompilation summary is in `results/summary.txt`; the full
decompiled sources are in `results/decompiled/`.

## Files

- `site/` — original Web Site source
- `inspect/` — C# metadata inspector (`.NET 9`)
- `analyze.py` — parser/decompiler/aggregator
- `results/requests.json` — cold/warm request timings from the VM
- `results/samples.zip`, `results/samples/` — DLLs, PDBs, `.compiled`,
  debug `.cs`, precompiled stubs
- `results/inspect.json` — full metadata for all 20 DLLs
- `results/results.json`, `results/summary.txt` — aggregated results
- `results/decompiled/` — `ilspycmd` output for every `App_Web_*.dll`
