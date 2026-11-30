using System.Text.Json;
internal static class HelperProofCli {
 public static int Main(string[] args) {
  try { CounterTransfer.SaveHelperProof(args);return 0; }
  catch(Exception error) { Console.Error.WriteLine(error);return 1; }
 }
}
internal static partial class CounterTransfer {
 public static void SaveHelperProof(string[] args) {
  Require(args.Length==2,"Existing DD binding and fresh helper receipt");
  var helpers=SoldierHelpers(args[0]);
  Require(helpers.Operators.Count==27,"Same27 DDS3 deformation helpers as the actual packed solve");
  using var f=new FileStream(args[1],FileMode.CreateNew);
  JsonSerializer.Serialize(f,helpers.Operators,new JsonSerializerOptions { WriteIndented=true,IncludeFields=true });
 }
}
