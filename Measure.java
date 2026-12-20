import java.io.*;
import java.util.*;
import java.util.stream.Collectors;
import java.util.zip.GZIPOutputStream;
import pascal.taie.Main;
import pascal.taie.World;
import pascal.taie.analysis.pta.PointerAnalysisResult;
import pascal.taie.ir.stmt.Cast;
import pascal.taie.ir.stmt.Invoke;
import pascal.taie.language.type.ReferenceType;
import pascal.taie.language.type.NullType;

/** Export projected client metrics per application method for matched comparisons. */
public class Measure {
    public static void main(String[] args) throws Exception {
        Main.main(Arrays.copyOfRange(args, 1, args.length));
        var world = World.get();
        PointerAnalysisResult result = world.getResult("pta");
        var cg = result.getCallGraph();
        var rows = new TreeMap<String,String>();
        var probes = new TreeMap<String,String>();
        for (var method : cg.reachableMethods().toList()) {
            if (!method.getDeclaringClass().isApplication() || method.isNative()) continue;
            int vars = 0, pts = 0, poly = 0, fail = 0, empty = 0;
            var ir = method.getIR();
            for (var v : ir.getVars()) {
                if (v.getType() instanceof ReferenceType && !(v.getType() instanceof NullType)) {
                    vars++;
                    int size = result.getPointsToSet(v).size();
                    pts += size;
                    if (size == 0) empty++;
                }
            }
            for (var stmt : ir) {
                if (stmt instanceof Invoke i) {
                    if ((i.isInterface() || i.isVirtual()) && cg.getCalleesOf(i).size() > 1) poly++;
                    if (method.getDeclaringClass().getName().equals("Cases") && i.getMethodRef().getName().equals("probe")) {
                        for (int j = 0; j < 2; j++) {
                            var types = result.getPointsToSet(i.getInvokeExp().getArg(j)).stream()
                                .map(o -> o.getType().toString()).sorted().collect(Collectors.joining("+"));
                            probes.put(method.getName() + j, types);
                        }
                    }
                } else if (stmt instanceof Cast c) {
                    var exp = c.getRValue();
                    if (result.getPointsToSet(exp.getValue()).stream().anyMatch(o ->
                            !world.getTypeSystem().isSubtype(exp.getCastType(), o.getType()))) fail++;
                }
            }
            rows.put(method.toString(), vars+"\t"+pts+"\t"+poly+"\t"+fail+"\t"+empty);
        }
        try (var out = new PrintWriter(new GZIPOutputStream(new FileOutputStream(args[0])))) {
            rows.forEach((m,r) -> out.println(m+"\t"+r));
            if (out.checkError()) throw new IOException("result write failed");
        }
        probes.forEach((k,v) -> System.out.println("PROBE " + k + "=" + v));
        System.out.println("METRICS " + rows.size() + " " + cg.getNumberOfMethods() + " " +
                result.getCSCallGraph().getNumberOfMethods());
    }
}
