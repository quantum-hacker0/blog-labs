using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;
using System.Text.Json;

static string TypeDisplayName(MetadataReader md, EntityHandle handle)
{
    if (handle.IsNil) return "";
    switch (handle.Kind)
    {
        case HandleKind.TypeDefinition:
            var td = md.GetTypeDefinition((TypeDefinitionHandle)handle);
            return FullTypeName(md, td);
        case HandleKind.TypeReference:
            var tr = md.GetTypeReference((TypeReferenceHandle)handle);
            var ns = md.GetString(tr.Namespace);
            var name = md.GetString(tr.Name);
            return string.IsNullOrEmpty(ns) ? name : ns + "." + name;
        case HandleKind.TypeSpecification:
            return "<typespec>";
        default:
            return handle.Kind.ToString();
    }
}

static string FullTypeName(MetadataReader md, TypeDefinition td)
{
    var ns = md.GetString(td.Namespace);
    var name = md.GetString(td.Name);
    return string.IsNullOrEmpty(ns) ? name : ns + "." + name;
}

var results = new List<object>();
foreach (var path in args)
{
    var bytes = File.ReadAllBytes(path);
    var sha256 = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
    using var pe = new PEReader(new MemoryStream(bytes));
    var md = pe.GetMetadataReader();
    var ad = md.GetAssemblyDefinition();
    var asmName = md.GetString(ad.Name);

    var types = new List<object>();
    int totalMethods = 0;
    int totalFields = 0;
    foreach (var handle in md.TypeDefinitions)
    {
        var td = md.GetTypeDefinition(handle);
        var full = FullTypeName(md, td);
        if (full == "<Module>") continue;
        int methods = td.GetMethods().Count;
        int fields = td.GetFields().Count;
        totalMethods += methods;
        totalFields += fields;
        types.Add(new
        {
            name = full,
            @base = TypeDisplayName(md, td.BaseType),
            methods,
            fields,
            isPublic = (td.Attributes & System.Reflection.TypeAttributes.VisibilityMask) == System.Reflection.TypeAttributes.Public
        });
    }

    var references = new List<object>();
    foreach (var handle in md.AssemblyReferences)
    {
        var ar = md.GetAssemblyReference(handle);
        references.Add(new
        {
            name = md.GetString(ar.Name),
            version = ar.Version.ToString()
        });
    }

    var resources = new List<string>();
    foreach (var handle in md.ManifestResources)
    {
        var mr = md.GetManifestResource(handle);
        resources.Add(md.GetString(mr.Name));
    }

    string? pdbPath = null;
    string? pdbGuid = null;
    string? peTimestamp = null;
    var stamp = pe.PEHeaders.CoffHeader.TimeDateStamp;
    if (stamp != 0)
    {
        try { peTimestamp = DateTimeOffset.FromUnixTimeSeconds(stamp).UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ssZ"); }
        catch { peTimestamp = stamp.ToString(); }
    }
    foreach (var entry in pe.ReadDebugDirectory())
    {
        if (entry.Type == DebugDirectoryEntryType.CodeView)
        {
            var cv = pe.ReadCodeViewDebugDirectoryData(entry);
            pdbPath = cv.Path;
            pdbGuid = cv.Guid.ToString();
        }
    }

    results.Add(new
    {
        file = Path.GetFileName(path),
        directory = Path.GetFileName(Path.GetDirectoryName(path)),
        bytes = bytes.Length,
        sha256,
        assembly = new { name = asmName, version = ad.Version.ToString(), mvid = md.GetGuid(md.GetModuleDefinition().Mvid).ToString() },
        pe_timestamp = peTimestamp,
        pdb = new { path = pdbPath, guid = pdbGuid },
        type_count = types.Count,
        method_count = totalMethods,
        field_count = totalFields,
        types,
        references,
        resources
    });
}
Console.WriteLine(JsonSerializer.Serialize(results, new JsonSerializerOptions { WriteIndented = true }));
