import pascal.taie.Main;
import pascal.taie.World;
import pascal.taie.analysis.pta.PointerAnalysisResult;
import pascal.taie.analysis.pta.toolkit.scaler.Scaler;
import pascal.taie.analysis.pta.toolkit.zipper.Zipper;

/** Separate, untimed diagnostic: compare method choices on one CI result. */
public class Inspect {
    public static void main(String[] args) {
        Main.main(args);
        PointerAnalysisResult ci = World.get().getResult("pta");
        var methods = ci.getCallGraph().reachableMethods().filter(m -> !m.isStatic()).toList();
        var z = Zipper.run(ci,"zipper");
        var s1 = Scaler.run(ci,"scaler=1000000");
        var s10 = Scaler.run(ci,"scaler=10000000");
        var s30 = Scaler.run(ci,"scaler");
        for (var m : methods) {
            System.out.println("DECISION\t" + m + "\t" + (z.contains(m) ? "2-obj" : "ci")
                + "\t" + s1.get(m) + "\t" + s10.get(m) + "\t" + s30.get(m));
        }
    }
}
