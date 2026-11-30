using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using GzsTool.Core.Qar;
using GzsTool.Core.Utility;
static class Program {
 const string Named="/Assets/tpp/pack/mission2/quest/mtbs/Command/quest_q42010.pftxs";
 static void Need(bool b,string s){if(!b)throw new InvalidDataException(s);}
 static string Sha(byte[] b)=>Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
 static void Save(string p,object o){using var f=new FileStream(p,FileMode.CreateNew);JsonSerializer.Serialize(f,o,new JsonSerializerOptions{WriteIndented=true});}
 static int Main(string[] a){
  Need(a.Length==2&&Directory.Exists(a[1]),"Exact original archive and new private directory required");
  using var archive=new FileStream(a[0],FileMode.Open,FileAccess.Read,FileShare.Read);
  Need(archive.Length==2001730560&&QarFile.IsQarFile(archive),"Original chunk3 header/size drift");
  var d=new QarFile();d.Read(archive);Need(d.Entries.Count==1948,"Original chunk3 count drift");
  ulong hash=Hashing.HashFileNameWithExtension(Named);var match=d.Entries.Where(x=>x.Hash==hash).ToArray();Need(match.Length==1,"Expected exactly one named texture companion");
  var e=match[0];
  Save(Path.Combine(a[1],"EXACT-PFTXS-DIRECTORY-ROW.PRIVATE.json"),new{archive=a[0],archiveBytes=archive.Length,directoryCount=d.Entries.Count,gamePath=Named,hash=hash.ToString("x16"),dataOffset=e.DataOffset,storedSize=e.UncompressedSize,decodedSize=e.CompressedSize,scope="One exact path lookup; no whole archive digest/census",priorReaderPayloadBound=40000});
  if(e.CompressedSize<=0||e.CompressedSize>40000||e.UncompressedSize<=0||e.UncompressedSize>40000){Console.WriteLine("SELECTED_RANGE_NOT_READ: exact member exceeds inherited 40000-byte selected payload bound");return 2;}
  Need(e.DataOffset>=32&&(long)e.DataOffset+e.UncompressedSize<=archive.Length,"Selected stored range outside archive");
  byte[] bytes;using(var s=e.Export(archive).DataStream()){using var br=new BinaryReader(s,Encoding.UTF8,true);bytes=br.ReadBytes((int)e.CompressedSize);Need(bytes.Length==e.CompressedSize&&s.ReadByte()==-1,"Selected decoded length differs");}
  Need(bytes.Length>=32&&Encoding.ASCII.GetString(bytes,0,4)=="PFTX","Selected payload is not PFTX");
  string p=Path.Combine(a[1],"quest_q42010.pftxs");using(var f=new FileStream(p,FileMode.CreateNew))f.Write(bytes);
  byte[] readback=File.ReadAllBytes(p);Need(bytes.SequenceEqual(readback),"Local copy readback mismatch");
  Save(Path.Combine(a[1],"SELECTED-PFTXS-READ.PRIVATE.json"),new{status="ONE_EXACT_PFTXS_SELECTED_RANGE_READ",gamePath=Named,hash=hash.ToString("x16"),dataOffset=e.DataOffset,storedSize=e.UncompressedSize,decodedBytes=bytes.Length,sha256=Sha(bytes),path=p,localReadbackIdentical=true,archiveWrite=false,wholeArchiveReadOrDigest=false});
  Console.WriteLine("SELECTED_PFTXS_READ "+bytes.Length+" "+Sha(bytes));return 0;
 }
}
