using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text.Json;
using GzsTool.Core.Fpk;
using GzsTool.Core.Pftxs;
using GzsTool.Core.Common;

static class Program {
 static string Sha(byte[] b)=>Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
 static void Need(bool b,string s){if(!b)throw new InvalidDataException(s);}
 static void Save(string p,object o){using var f=new FileStream(p,FileMode.CreateNew,FileAccess.Write);JsonSerializer.Serialize(f,o,new JsonSerializerOptions{WriteIndented=true});}
 static int Main(string[] a){
  try {
   if(a[0]=="pack"){
    var j=JsonDocument.Parse(File.ReadAllText(a[1])).RootElement;
    string root=j.GetProperty("contentRoot").GetString()!,outdir=j.GetProperty("outputRoot").GetString()!,verify=j.GetProperty("verifyRoot").GetString()!;
    var reports=new List<object>();
    foreach(string group in new[]{"fpk","fpkd"}){
     var rows=j.GetProperty("members").EnumerateArray().Where(x=>x.GetProperty("group").GetString()==group).OrderBy(x=>x.GetProperty("gamePath").GetString(),StringComparer.Ordinal).ToArray();
     Need(rows.Length==3,"Exactly three members per companion");
     var f=new FpkFile{FpkType=group=="fpk"?FpkType.Fpk:FpkType.Fpkd};
     foreach(var row in rows)f.Entries.Add(new FpkEntry{FilePath=row.GetProperty("gamePath").GetString()!});
     string p=Path.Combine(outdir,"nlab_range_board01."+group);
     using(var o=new FileStream(p,FileMode.CreateNew,FileAccess.ReadWrite,FileShare.None))f.Write(o,new FileSystemDirectory(root));
     var re=new FpkFile();var members=new List<object>();
     using(var s=new FileStream(p,FileMode.Open,FileAccess.Read,FileShare.Read)){
      re.Read(s);Need(re.Entries.Count==3&&re.References.Count==0,"Unexpected companions/references");Need(re.FpkType==f.FpkType,"Wrong FPK type");
      foreach(var ent in re.Entries){
       var row=rows.Single(x=>x.GetProperty("gamePath").GetString()==ent.FilePath);
       using var ds=ent.Export(s).DataStream();using var memory=new MemoryStream();ds.CopyTo(memory);byte[] b=memory.ToArray();
       Need(b.LongLength==row.GetProperty("bytes").GetInt64()&&Sha(b)==row.GetProperty("sha256").GetString(),"Reopened payload mismatch: "+ent.FilePath);
       string target=Path.Combine(verify,group,ent.FilePath.TrimStart('/').Replace('/',Path.DirectorySeparatorChar));Directory.CreateDirectory(Path.GetDirectoryName(target)!);using(var q=new FileStream(target,FileMode.CreateNew))q.Write(b);
       members.Add(new{gamePath=ent.FilePath,bytes=b.Length,sha256=Sha(b),offset=ent.DataOffset,storedSize=ent.DataSize,readback=target});
      }
     }
     reports.Add(new{group,path=p,bytes=new FileInfo(p).Length,sha256=Sha(File.ReadAllBytes(p)),type=(byte)re.FpkType,referenceCount=re.References.Count,members});
    }
    Save(a[2],new{tool="actual retained GzsTool.Core API",containers=reports});return 0;
   }
   if(a[0]=="pftxs"){
    var p=new PftxsFile();using(var s=new FileStream(a[1],FileMode.Open,FileAccess.Read,FileShare.Read))p.Read(s);
    Need(p.Files.Count==p.FileCount&&p.FileCount>0&&p.FileCount<1000,"Texture group count");
    var groups=p.Files.Select((g,i)=>new{index=i,hash=g.Hash.ToString("x16"),entries=g.Entries.Select(e=>new{hash=e.Hash.ToString("x16"),offset=e.Offset,bytes=e.Size,actualBytes=e.Data.Length,sha256=Sha(e.Data),nameResolved=e.FileNameFound,path=e.FileNameFound?e.FilePath:null}).ToArray()}).ToArray();
    Save(a[2],new{path=a[1],bytes=new FileInfo(a[1]).Length,sha256=Sha(File.ReadAllBytes(a[1])),declaredSize=p.Size,fileCount=p.FileCount,groups});return 0;
   }
   throw new InvalidDataException("Unknown explicit operation");
  }catch(Exception ex){Console.Error.WriteLine(ex);return 1;}
 }
}
