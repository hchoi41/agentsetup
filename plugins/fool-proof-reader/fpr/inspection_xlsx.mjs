// All formula addresses and operations originate in this exporter. No case-supplied formulas.
import fs from "node:fs/promises";
import path from "node:path";
import {Workbook, SpreadsheetFile} from "@oai/artifact-tool";

const [source, destination, stage, preview] = process.argv.slice(2);
const p = JSON.parse(await fs.readFile(source, "utf8"));
const book = Workbook.create();
const sheets = p.sheets.map(spec => book.worksheets.add(spec.name));
const navy="#142F47", sea="#126858", blue="#134AA4", ink="#20364A", dim="#4A6177",
      ice="#F0F5F8", pale="#D9F0E9", gold="#FFF0B8", white="#FFFFFF";
const colors = Object.freeze({PASS:[pale,sea],FAIL:["#FFE0D7","#9D3616"],CONFLICT:["#F0E5FA","#67279C"],
  HOLD:["#FFEAC7","#80520F"],OPEN:["#FFEAC7","#80520F"],DONE:[pale,sea],READY:[pale,sea]});
const f=(opts={})=>({name:"Arial",size:10,color:ink,...opts});
const col=i=>String.fromCharCode(i+66);
const log=[];
const textWidth=t=>Array.from(t).reduce((a,c)=>a+(c.codePointAt(0)>255?14:/[M%W@]/.test(c)?12:/[ilI ,.:]/.test(c)?4:8),0);
function height(v,w){
  let lines=0;
  for(const t of String(v??"").split("\n")){
    lines++;
    let used=0;
    for (const word of t.split(" ")){
      const size=textWidth(word)+4;
      if(used && used+size>w-14){lines++;used=0;}
      used+=size;
      while(used>w-14){lines++;used-=w-14;}
    }
  }
  return 12+lines*19;
}
for (const [index,s] of sheets.entries()){
  const spec=p.sheets[index], w=spec.widths, end=col(w.length-1);
  const visible=spec.name==="Decision"?16+p.info.length+p.checks.length:Math.max(spec.rows.length+11,21);
  const r=a=>s.getRange(a), span=i=>"B"+i+":"+end+i;
  const row=(i,h)=>{
    if(h>502) throw Error("Long label in "+s.name+" row "+i+". Export without --xlsx for the full record.");
    r("A"+i).format.rowHeightPx=h;
  };
  const note=(i,t,opts={})=>{
    const z=span(i);
    r(z).merge();
    put("B"+i,t);
    r(z).format.font=f({color:dim,...opts});
    r(z).format.wrapText=true;
    row(i,Math.max(29,height(t,w.reduce((a,b)=>a+b,0))*((opts.size??10)/10)));
  };
  const proof={name:s.name,freeze:spec.freeze,values:{},formulas:{},filter:null};
  log.push(proof);
  const put=(address,v)=>{
    if(v===undefined||v===null||v==="")return;
    let actual=v;
    if(typeof actual==="string"){
      if(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/.test(actual))throw Error("Use the JSON report to inspect control characters.");
      if(/^[\s]*[=+@-]/.test(actual)) actual="Text  "+actual;
    }
    r(address).values=[[actual]];
    proof.values[address]=actual;
  };
  const formula=(address,expression,expected)=>{
    r(address).formulas=[["="+expression]];
    proof.formulas[address]=[expression,expected];
  };
  const tint=(address,val)=>{
    if(!Object.hasOwn(colors,val))return;
    const [bg,fg]=colors[val];
    r(address).format.fill=bg;
    r(address).format.font=f({bold:true,color:fg});
    r(address).format.horizontalAlignment="center";
  };
  const line=(i,data,header=false)=>{
    const a=span(i);
    r(a).format.wrapText=true;
    if(header){
      r(a).format.fill=navy;
      r(a).format.font=f({bold:true,color:white});
      r(a).format.horizontalAlignment="center";
    }else if(i%2===0)r(a).format.fill=ice;
    let h=header?35:32;
    for(const [j,v]of data.entries()){
      const addr=col(j)+i;
      put(addr,v);
      if(!header)tint(addr,v);
      h=Math.max(h,height(proof.values[addr]??"",w[j]));
    }
    row(i,h);
  };
  const conditional=address=>{
    for(const val of ["PASS","FAIL","HOLD"]){
      const [fill,color]=colors[val];
      r(address).conditionalFormats.addCustom("="+address+'="'+val+'"',{fill,font:{bold:true,color}});
    }
    r(address).format.horizontalAlignment="center";
    r(address).format.font=f({bold:true});
  };
  s.showGridLines=false;
  r("A1:"+end+visible).format.font=f();
  r("A1:"+end+visible).format.verticalAlignment="center";
  r("A1").format.columnWidthPx=17;
  w.forEach((v,i)=>{r(col(i)+"1").format.columnWidthPx=v;});
  row(1,8);
  s.freezePanes.freezeRows(spec.freeze);
  note(2,spec.title,{size:17,bold:true,color:navy});
  r(span(2)).format.borders={bottom:{style:"thin",color:sea}};
  row(2,39);
  row(4,10);
  if(spec.name==="Decision"){
    note(3,spec.hint,{size:12,bold:true,color:navy});
    line(5,["Scope of review","Finding","Requested procedures","Mode","Overall review"],true);
    line(6,spec.rows[0]);
    r("F6").format.font=f({size:14,bold:true,color:colors[spec.rows[0][4]][1]});
    for (const a of ["C6","D6","E6","F6"])r(a).format.horizontalAlignment="center";
    row(7,10);
    line(8,["Condition","Result","Question","Required test","Recorded evidence"],true);
    p.checks.forEach((a,j)=>line(9+j,a));
    const start=9+p.checks.length;
    row(start,10);
    let n=start+1;
    if(p.trial){
      const phrase=p.trial.swap?"Try the swap on Experiment. The same totals can produce a different answer. The recorded result above stays fixed.":"Edit a value on Experiment to test "+p.trial.id+". The recorded result above stays fixed.";
      note(n,phrase,{bold:true,color:sea});
      r(span(n++)).format.fill=pale;
    }
    for(const [label,t]of p.info){
      const h=label==="Next action";
      r("C"+n+":F"+n).merge();
      put("B"+n,label);put("C"+n,t);
      r("B"+n).format.font=f({bold:true,color:h?navy:sea});
      r("C"+n+":F"+n).format.font=f({color:h?navy:ink,bold:h,size:label.includes("SHA")?9:10});
      r(span(n)).format.wrapText=true;
      row(n,Math.max(31,height(label,w[0]),height(t,w.slice(1).reduce((a,b)=>a+b,0))));
      if(h)r(span(n)).format.fill="#E3EEF7";
      n++;
    }
    note(n,p.label,{italic:true,color:dim});
    proof.last=n;
  }else if(spec.name==="Recalculate"){
    const t=p.money;
    if(!Number.isInteger(t.basis)||t.basis<1||t.basis>10000)throw Error("Invalid approved rate");
    const moneyFormat='#,##0.00;(#,##0.00);0.00', precision='#,##0.000000;(#,##0.000000);0.000000';
    const help="Change yellow amounts in the trial column. Use at most two decimal places and an absolute value up to 100,000,000.";
    note(3,help);
    line(5,["Input or test","Recorded","Trial","Unit","How to check"],true);
    const names=[t.codes[0],t.codes[1],t.codes[2],"Reported amount"];
    const read=["Start with the base from "+t.input_id+".","Subtract this adjustment before applying the rate.",
                "Approved rate from "+t.reference+". The same rate must apply in both columns.",
                "Use the amount actually shown on the report."];
    for(let j=0;j<4;j++){
      const i=6+j;
      line(i,[names[j],t.values[j],j===2?null:t.values[j],j===2?"Rate":t.unit,read[j]]);
      r("C"+i+":D"+i).setNumberFormat(j===2?'0.00%':moneyFormat);
      if(j===2)formula("D8","C8",t.values[j]);
      else{
        r("D"+i).format.fill=gold;
        r("D"+i).format.font=f({bold:true,color:blue});
      }
    }
    line(10,["Inputs usable",null,null,"","Any missing or invalid amount or a changed rate leaves the test on hold."]);
    row(11,10);
    line(12,["Net base",null,null,t.unit,"First amount less adjustment, calculated in cents."]);
    line(13,["Before rounding",null,null,t.unit,"Net base multiplied by the approved rate."]);
    line(14,["Amount due",null,null,t.unit,"Round once to the nearest cent. Exact halves go away from zero."]);
    line(15,["Reported less due",null,null,t.unit,"Positive means the reported figure exceeds the amount due."]);
    line(16,["Amount test",null,null,"","The two amounts must agree at the specified precision."]);
    for(const q of ["C","D"]){
      const check=[6,7,9].map(i=>{
        const a=q+i;
        return 'ISNUMBER('+a+'),ABS('+a+')<=100000000,'+a+'=ROUND('+a+',2)';
      });
      check.push('ISNUMBER('+q+'8),'+q+'8='+t.basis+'/10000');
      formula(q+"10",'IFERROR(IF(AND('+check.join(",")+'),"PASS","HOLD"),"HOLD")',"PASS");
      conditional(q+"10");
      const verified=expr=>'IF('+q+'10="PASS",'+expr+',"")';
      const cents=a=>'ROUND('+q+a+'*100,0)';
      const precise=cents(12)+'*ROUND('+q+'8*10000,0)';
      formula(q+"12",verified('('+cents(6)+'-'+cents(7)+')/100'),t.net);
      formula(q+"13",verified('('+precise+')/1000000'),t.unrounded);
      formula(q+"14",verified('SIGN('+q+'13)*INT((ABS('+precise+')+5000)/10000)/100'),t.payable);
      formula(q+"15",verified('('+cents(9)+'-'+cents(14)+')/100'),t.gap);
      formula(q+"16",'IFERROR(IF('+q+'10="PASS",IF('+q+'15=0,"PASS","FAIL"),"HOLD"),"HOLD")',t.result);
      conditional(q+"16");
    }
    r("C12:D15").setNumberFormat(moneyFormat);
    r("C13:D13").setNumberFormat(precision);
    r("B14:F14").format.fill=pale;
    r("B14:F14").format.font=f({bold:true,color:sea});
    r("B16:F16").format.borders={top:{style:"thin",color:sea}};
    r("B16").format.font=f({bold:true});
    r("C6:D9").format.horizontalAlignment="right";
    r("C12:D15").format.horizontalAlignment="right";
    row(17,10);
    const question=t.tie?"Try a half-cent boundary. Type "+t.tie+" in D6. Compare the amount before rounding with the amount due.":
      "Try a change of one cent in D9. Check the sign of the difference, then restore the original value.";
    note(18,question,{bold:true,color:sea});
    r(span(18)).format.fill=pale;
    note(19,"The trial tests only "+t.check+". It cannot change the recorded finding on Decision. Use a copy for experiments.");
    note(20,"The formulas use integer cents and a rate in basis points. The parentheses in the amount columns indicate negative values.");
    proof.last=20;
  }else if(spec.name==="Experiment"){
    const t=p.trial;
    const hint=t.clock?
      "Edit yellow minutes from 0 to 1,439. Try the cutoff itself, then one minute earlier. Check the recorded time against your trial.":
      "Edit yellow whole numbers up to ±1 trillion. Compare the recorded and trial results. Blank, fractional or invalid entries stay on hold.";
    note(3,hint);
    line(5,["Member","Recorded","Limit","Original","Trial input",t.clock?"Trial UTC":"Change","Trial result","Trial vs limit"],true);
    const last=5+spec.rows.length;
    if(!["<","<=",">",">=","="].includes(t.op))throw Error("Unknown comparator");
    spec.rows.forEach((data,j)=>{
      const i=j+6;
      line(i,data);
      const v="F"+i,d="D"+i,m="H"+i;
      const guard=t.clock?'AND('+v+'>=0,'+v+'<1440)':"ABS("+v+")<=1000000000000";
      const good='AND(ISNUMBER('+v+'),'+v+'=INT('+v+'),'+guard+')';
      r(v).format.fill=gold;
      r(v).format.font=f({bold:true,color:blue});
      r(v).format.horizontalAlignment="center";
      r("C"+i+":E"+i).format.horizontalAlignment="center";
      r("G"+i+":I"+i).format.horizontalAlignment="center";
      formula(m,'IFERROR(IF('+good+',IF('+v+t.op+d+',"PASS","FAIL"),"HOLD"),"HOLD")',data[3]);
      conditional(m);
      formula("G"+i,'IF('+m+'="HOLD","",'+v+(t.clock?'/1440':'-C'+i)+')',t.clock?data[1]/1440:0);
      formula("I"+i,'IF('+m+'="HOLD","",'+v+'-'+d+')',data[1]-data[2]);
      r("I"+i).setNumberFormat('+#,##0;(#,##0);0');
      if(t.clock)r("G"+i).setNumberFormat("hh:mm");
    });
    const n=last+2;
    row(last+1,10);
    line(n,["All listed members",null,null,t.verdict,null,"Trial",null,null]);
    const zone="H6:H"+last;
    formula("H"+n,'IF(COUNTIF('+zone+',"FAIL")>0,"FAIL",IF(COUNTIF('+zone+',"PASS")='+spec.rows.length+',"PASS","HOLD"))',t.verdict);
    conditional("H"+n);
    r(span(n)).format.borders={top:{style:"thin",color:sea}};
    r("B"+n).format.font=f({bold:true});
    note(n+1,"Test for "+t.id+"     Observed "+t.op+" limit     Unit   "+(t.clock?"minutes from midnight UTC":t.unit),{bold:true,color:sea});
    note(n+2,"Trial vs limit is the signed difference. Parentheses mean negative. The recorded decision stays unchanged.");
    note(n+3,"This experiment covers one condition on the listed members. Other evidence, completeness and procedures remain separate.");
    proof.last=n+3;
    if(t.swap && t.rows.length<=800){
      const [a,left,b,right]=t.swap;
      const start=n+5;
      row(n+4,10);
      note(start,"Keep the total unchanged. Enter "+left+" in F"+a+" and "+right+" in F"+b+". Recheck the result for all listed members.",{bold:true,color:sea});
      r(span(start)).format.fill=pale;
      line(start+1,["Value sum","Recorded",null,null,"Trial",null,"Same sum?","Same result?"],true);
      const j=start+2;
      const sum=t.rows.reduce((x,y)=>x+y[1],0);
      const valid='COUNTIF('+zone+',"HOLD")=0';
      line(j,[t.clock?"UTC minutes":"Listed observations",null,null,null,null,null,null,null]);
      formula("C"+j,"SUM(C6:C"+last+")",sum);
      formula("F"+j,"IF("+valid+',SUM(F6:F'+last+'),"")',sum);
      formula("H"+j,'IF('+valid+',IF(C'+j+'=F'+j+',"Yes","No"),"HOLD")',"Yes");
      formula("I"+j,'IF('+valid+',IF(E'+n+'=H'+n+',"Yes","No"),"HOLD")',"Yes");
      r("C"+j+":I"+j).format.horizontalAlignment="center";
      r("H"+j+":I"+j).format.font=f({bold:true,color:sea});
      note(j+1,"The sum checks only whether the numbers add up. Each observation must also match the correct member and limit.");
      proof.last=j+1;
    }
  }else{
    note(3,spec.hint);
    spec.rows.forEach((data,i)=>line(5+i,data,i===0));
    proof.last=4+spec.rows.length;
    proof.filter="B5:"+end+proof.last;
  }
  proof.end=end;
}
await fs.writeFile(path.join(stage,"layout.json"),JSON.stringify(log));
const errors=await book.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#N/A|#NAME\\?|#NUM!|#NULL!",options:{useRegex:true,maxResults:20},summary:"final formula error scan"});
await fs.writeFile(path.join(stage,"scan.txt"),errors.ndjson??"");
if(preview){
  for(const [i,s] of sheets.entries()){
    const meta=log[i];
    const img=await book.render({sheetName:s.name,range:"A1:"+meta.end+Math.min(27,meta.last),scale:1,format:"png"});
    await fs.writeFile(path.join(stage,s.name+".png"),new Uint8Array(await img.arrayBuffer()));
  }
}
const file=await SpreadsheetFile.exportXlsx(book);
await file.save(destination);
