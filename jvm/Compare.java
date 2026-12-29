import org.camunda.feel.api.FeelEngineBuilder;
import org.kie.internal.utils.KieHelper;
import org.kie.api.io.ResourceType;
import java.nio.file.*;
import java.util.*;

class Compare {
    static void run(String domain) throws Exception {
        var rows = new ArrayList<Map<String,Object>>();
        var oracle = new ArrayList<String>();
        String[] keys={"flagged","quantity","cents","days","kind"};
        for (String line : Files.readAllLines(Path.of(domain+".csv"))) {
            var fields=line.split(",");
            var x=new HashMap<String,Object>();
            for(int i=0;i<5;i++)x.put(keys[i],Integer.parseInt(fields[i]));
            rows.add(x); oracle.add(fields[5]);
        }
        boolean buy=domain.equals("procurement");
        String a=buy?"director":"safety", b=buy?"finance":"quality";
        String test=buy?"< 2":">= 2";
        int threshold=buy?200000:75000;
        String feel="if flagged = 1 or (kind = 0 and quantity "+test+") then \""+a+"\" else if cents >= "+threshold+" or days < 0 then \""+b+"\" else \"manager\"";
        var engine=FeelEngineBuilder.forJava().build();
        var parsed=engine.parseExpression(feel);
        if(!parsed.isSuccess())throw new IllegalArgumentException(parsed.failure().toString());
        var ast=parsed.parsedExpression();
        String drl="""
          package local
          import java.util.Map
          global java.util.List result
          dialect "mvel"
          rule "flag" salience 3 activation-group "route"
          when Map(this["flagged"] == 1 || (this["kind"] == 0 && this["quantity"] %s))
          then result.add("%s"); end
          rule "cost" salience 2 activation-group "route"
          when Map(this["cents"] >= %d || this["days"] < 0)
          then result.add("%s"); end
          rule "fallback" salience 1 activation-group "route"
          when Map()
          then result.add("manager"); end
          """.formatted(test,a,threshold,b);
        var session=new KieHelper().addContent(drl,ResourceType.DRL).build().newKieSession();
        var result=new ArrayList<Object>();
        session.setGlobal("result",result);
        for(int t=0;t<30;t++)for(int i=0;i<2;i++){
            boolean cam=(t+i)%2==0;
            result.clear();
            long start=System.nanoTime();
            for(var row:rows){
                if(cam)result.add(engine.evaluate(ast,row).result());
                else {
                    var id=session.insert(row);
                    session.fireAllRules();
                    session.delete(id);
                }
            }
            double elapsed=(System.nanoTime()-start)/1000.0/rows.size();
            if (!oracle.equals(result))throw new AssertionError("route mismatch "+domain+" "+cam);
            if(t>=20)System.out.println(domain+","+(cam?"FEEL":"Drools")+","+elapsed);
        }
        session.dispose();
    }
    public static void main(String[] args)throws Exception {run("maintenance");run("procurement");}
}
