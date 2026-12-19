// The CLI passes only validated JSON and private staging paths to this module.
import fs from "node:fs/promises";
import path from "node:path";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const [source, output, previews] = process.argv.slice(2);
const p = JSON.parse(await fs.readFile(source, "utf8"));
const wb = Workbook.create();
const view = wb.worksheets.add("Compare");
const map = wb.worksheets.add("Metric index");
const H = p.header, IH = p.indexHeader, last = H + p.rows.length;
const metrics = p.rows.filter(x => x.item);
const end = IH + metrics.length;
const ink = "#142A45", navy = "#203B61", blue = "#195B93", grey = "#465D75";
const white = "#FFFFFF", hair = "#C2CEDB", rule = "#5479AC";
const font = (opts = {}) => ({name: "Arial", size: 10, color: ink, ...opts});
const cell = (s, r) => s.getRange(r);
const fmt = (s, r, f) => { cell(s, r).format = f; };
const literal = x => typeof x === "string" && x.startsWith("=") ? "'" + x : x;
const write = (s, r, v) => { cell(s, r).values = [v.map(literal)]; };
const fx = (s, r, expr) => { cell(s, r).formulas = [[expr]]; };
const rowPx = (s, r, px) => { cell(s, "A"+r).format.rowHeightPx = Math.ceil(px); };
const letter = i => String.fromCharCode(65 + i);
const widthText = value => Array.from(String(value)).reduce((sum, c) =>
  sum + (c.codePointAt(0) > 255 ? 14 : /[MW@%]/.test(c) ? 12 : /[ilI ,.:]/.test(c) ? 4 : 8), 0);
function lines(str, width) {
  let line = 1, used = 0;
  for (const word of String(str).split(" ")) {
    let px = widthText(word) + 4;
    if (used && used + px > width - 14) { line++; used = 0; }
    while (px > width - 14) { line++; px -= width - 14; }
    used += px;
  }
  return line;
}
function fit(s, r, px) {
  if (px > 532) throw Error("Shorten the text on " + s.name + " row " + r + " or put detail in a source.");
  rowPx(s, r, Math.max(30, px));
}
function setup(s, cols, finish, head) {
  s.showGridLines = false;
  const all = "A1:" + letter(cols.length - 1) + finish;
  fmt(s, all, {font: font(), verticalAlignment: "center"});
  cols.forEach((w, i) => { cell(s, letter(i)+"1").format.columnWidthPx = w; });
  rowPx(s, 1, 10);
  rowPx(s, 2, 36);
  rowPx(s, 3, 25);
  rowPx(s, 4, 24);
  s.freezePanes.freezeRows(head);
}
function intro(s, title, endCol, prompt, scope) {
  write(s, "A2", [title]);
  fmt(s, "A2:"+endCol+"2", {font: font({size: 15, bold: true}),
    borders: {bottom: {style: "thin", color: rule}}});
  write(s, "A3", [prompt]);
  write(s, "A4", [scope]);
  fmt(s, "A3", {font: font({bold:true})});
  fmt(s, "A4", {font: font({color:grey,italic:true})});
}
function headers(s, addr, words) {
  write(s, addr, words);
  fmt(s, addr, {font: font({bold: true, color:white}), fill: ink,
    horizontalAlignment: "center", verticalAlignment: "center", wrapText: true,
    borders: {insideVertical: {style:"thin",color:white}}});
}
function paint(s, range, expression, fill, text) {
  cell(s, range).conditionalFormats.addCustom(expression, {fill, font:{color:text, bold:true}});
}
const maxWidth = (arr, base, limit) => Math.min(limit, Math.max(base, ...arr.map(x => widthText(x) + 26)));
const wideNumbers = metrics.some(({item:m}) => [m.a,m.b].some(v =>
  typeof v === "number" && (Math.abs(v)>=1e8 || digits(v)>6)));
const minNumeric = wideNumbers ? 224 : 136;
const aWidth = maxWidth([p.a, ...metrics.map(x=>x.item.a)], minNumeric, 240);
const bWidth = maxWidth([p.b, ...metrics.map(x=>x.item.b)], minNumeric, 240);
const gWidth = maxWidth(metrics.map(x=>x.item.id), 92, 160);
const mWidth = maxWidth(metrics.map(x=>x.item.metric), 260, 330);
const unitWidth = maxWidth(metrics.map(x=>x.item.unit), 90, 140);
const widths = [mWidth, unitWidth, aWidth, bWidth, wideNumbers ? 246 : 122, 112, gWidth, 102, 16, 250, 250, 260];
const mapWidths = [gWidth+14, mWidth, 330, 164, 164, 164, 164, 164, 105];
setup(view, widths, last, H);
setup(map, mapWidths, end, IH);
view.tabColor = navy;
intro(view, "A and B comparison", "H", p.question, p.scope);
intro(map, "Metric index", "I", "Filter the group levels to find a metric. Select its ID to open the comparison row.",
      p.coverage ?? "The metric follows the last applicable group. Shorter paths have blank levels.");
rowPx(map, 5, 10);
rowPx(map, IH, 34);
headers(map, "A"+IH+":I"+IH, ["ID","Metric","Definition","Level 1","Level 2","Level 3","Level 4","Level 5","Type"]);

write(view, "A5:G5", ["All metrics", "Compared", "Same", "Different", "Unknown", "Review", "N/A"]);
fmt(view, "A5:G5", {font: font({bold:true,color:grey}),fill:"#EDF2F8",horizontalAlignment:"center"});
fmt(view, "A6:G6", {font: font({bold:true,size:13}),fill:"#F5F8FB",horizontalAlignment:"center"});
rowPx(view, 5, 24);
rowPx(view, 6, 31);
write(view, "A7", ["Use the outline to collapse groups. Edit blue values and their sources. Differences are B minus A. Rate gaps use percentage points (pp)."]);
fmt(view, "A7", {font:font({color:grey,italic:true})});
rowPx(view, 7, 28);
headers(view, "A"+H+":H"+H, ["Metric","Unit","A · "+p.a,"B · "+p.b,"B − A","Result","ID","Basis"]);
headers(view, "J"+H+":L"+H, ["A evidence","B evidence","Explanation"]);
fit(view, H, 14 + 19*Math.max(lines("A · "+p.a, aWidth),lines("B · "+p.b,bWidth)));
fmt(view, "C"+H, {fill:"#225A8B"});
fmt(view, "D"+H, {fill:"#38558C"});
const band = ["#264870","#B8CCE5","#D9E5F4","#E5EDF8","#F0F4FA"];
const count = (a,b,what) => 'COUNTIFS(F'+a+':F'+b+',"'+what+'")';
const total = (a,b) => "COUNTA(G"+a+":G"+b+")";
const test = (r, kind) => {
  const type = kind === "text" ? "ISTEXT" : "ISNUMBER";
  // A nonnumeric prefix protects leading zeros in engines that coerce numeric-looking text.
  const same = kind === "text" ? 'EXACT("t"&C'+r+',"t"&D'+r+')' : "SIGN(D"+r+"-C"+r+")=0";
  const unknown = 'OR(C'+r+'="Unknown",D'+r+'="Unknown",LEN(TRIM(C'+r+'&""))=0,LEN(TRIM(D'+r+'&""))=0)';
  const na = 'OR(C'+r+'="N/A",D'+r+'="N/A")';
  const aligned = 'AND(H'+r+'="Aligned",LEN(TRIM(J'+r+'))>0,LEN(TRIM(K'+r+'))>0)';
  const types = "AND("+type+"(C"+r+"),"+type+"(D"+r+"))";
  return '=IF('+unknown+',"Unknown",IF(NOT('+aligned+'),"Review",IF('+na+
    ',IF(LEN(TRIM(L'+r+'))>0,"N/A","Review"),IF(NOT('+types+'),"Review",IF('+same+',"Same","Different")))))';
};
function digits(v) {
  if (typeof v !== "number") return 0;
  const [s,e] = String(v).toLowerCase().split("e");
  return Math.max(0, (s.split(".")[1] ?? "").length - Number(e ?? 0));
}
function formats(m) {
  const rate = m.kind === "rate", loss = rate ? 2 : 0;
  const n = Math.max(rate ? 1 : 0, digits(m.a)-loss, digits(m.b)-loss);
  const magnitude = Math.max(1,...[m.a,m.b].filter(v=>typeof v==="number").map(Math.abs));
  const places = Math.floor(Math.log10(magnitude)) + 1 + loss;
  const base = n+places>17 ? "0.00000000000000E+00" : "#,##0"+(n?"."+"0".repeat(n):"");
  const delta = base + (rate ? '" pp"' : "");
  return [base+(rate?"%":""), "+"+delta+";-"+delta+";"+delta];
}

let ix = IH;
for (const row of p.rows) {
  const {r, level, item:m} = row;
  if (!m) {
    const text = "   ".repeat(level) + "L" + (level+1) + "    " + row.group;
    const style = {bold: true, color:level ? ink:white};
    write(view,"A"+r,[text]);
    fmt(view, "A"+r+":H"+r, {font:font(style),fill:band[level],borders:{
      top:{style:"thin",color:level===0 ? navy:hair}}});
    fx(view,"C"+r,'="Metrics   "&'+total(r+1,row.end));
    fx(view,"D"+r,'="Different   "&'+count(r+1,row.end,"Different"));
    fx(view,"E"+r,'="Open   "&('+count(r+1,row.end,"Unknown")+'+'+count(r+1,row.end,"Review")+')');
    fmt(view, "C"+r+":E"+r,{horizontalAlignment:"center"});
    fmt(view, "A"+r, {wrapText:true});
    fit(view, r, (level===0 ? 15:10) + 18*lines(text,mWidth));
    continue;
  }
  ix++;
  const tint = ix%2 ? white : "#F7F9FC";
  const val = [m.metric,m.unit,m.a,m.b,null,null,m.id,m.basis,null,m.source_a,m.source_b,m.note ?? null];
  if (m.kind === "text") cell(view,"C"+r+":D"+r).setNumberFormat("@");
  write(view,"A"+r+":L"+r,val);
  fmt(view,"A"+r+":H"+r,{fill:tint,wrapText:true});
  fmt(view,"J"+r+":L"+r,{fill:tint,wrapText:true,font:font({color:blue})});
  fmt(view,"B"+r,{font:font({color:grey}),horizontalAlignment:"center"});
  fmt(view,"C"+r+":D"+r,{font:font({color:blue}),horizontalAlignment:m.kind==="text"?"left":"right"});
  fmt(view,"F"+r+":H"+r,{horizontalAlignment:"center"});
  fmt(view,"G"+r,{font:font({color:grey})});
  fmt(view,"H"+r,{font:font({color:blue})});
  cell(view,"H"+r).dataValidation = {rule:{type:"list",values:["Aligned","Review"]}};
  fx(view, "F"+r, test(r,m.kind));
  if (m.kind !== "text") {
    const [valueFormat, gapFormat] = formats(m);
    cell(view,"C"+r+":D"+r).setNumberFormat(valueFormat);
    cell(view,"E"+r).setNumberFormat(gapFormat);
    fmt(view,"C"+r+":E"+r,{wrapText:false});
    let delta = "(D"+r+"-C"+r+")"+(m.kind==="rate"?"*100":"");
    if (row.scale !== undefined) {
      const n=row.scale, places=Math.max(0,n-(m.kind==="rate"?2:0));
      delta="IF(AND(C"+r+"=ROUND(C"+r+","+n+"),D"+r+"=ROUND(D"+r+","+n+")),ROUND("+delta+","+places+"),"+delta+")";
    }
    fx(view,"E"+r,'=IF(OR(F'+r+'="Same",F'+r+'="Different"),'+delta+',"")');
  }
  fit(view,r,11 + 18*Math.max(...val.map((v,i)=>v===null ? 1 : lines(v,widths[i]))));
  const info = [m.id,m.metric,m.definition,...m.groups,...Array(5-m.groups.length).fill(null),m.kind];
  write(map,"A"+ix+":I"+ix,info);
  fmt(map,"A"+ix+":I"+ix,{fill:tint,wrapText:true});
  fmt(map,"A"+ix,{font:font({color:blue,bold:true})});
  fmt(map,"D"+ix+":H"+ix,{font:font({color:grey})});
  fit(map,ix,12 + 18*Math.max(...info.map((v,i)=>v===null ? 1 : lines(v,mapWidths[i]))));
}
fx(view,"A6","="+total(H+1,last));
fx(view,"B6","=SUM(C6:D6)");
["Same","Different","Unknown","Review","N/A"].forEach((name,i)=>{
  fx(view,letter(2+i)+"6","="+count(H+1,last,name));
});
const results = "F"+(H+1)+":F"+last;
paint(view,results,'=$F'+(H+1)+'="Different"',"#DCEBFF","#15477D");
paint(view,results,'=$F'+(H+1)+'="Unknown"',"#FFF0CC","#805014");
paint(view,results,'=$F'+(H+1)+'="Review"',"#FBE4DD","#8A321F");
paint(view,"C"+(H+1)+":D"+last,'=AND($G'+(H+1)+'<>"",OR(C'+(H+1)+'="Unknown",ISBLANK(C'+(H+1)+')))',"#FFF4D6","#754311");
paint(view,"H"+(H+1)+":H"+last,'=$H'+(H+1)+'="Review"',"#FBE4DD","#8A321F");
wb.recalculate();
const errors = await wb.inspect({kind:"match", searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!|#SPILL!|#CALC!",
  options:{useRegex:true,maxResults:30},summary:"formula errors",maxChars:1500});
const table = await wb.inspect({kind:"table",range:"Compare!A5:H"+Math.min(last,14),
  include:"values,formulas",tableMaxRows:10,tableMaxCols:8,maxChars:3200});
const summary = cell(view, "A6:G6").values[0];
const expected = {Same:0,Different:0,Unknown:0,Review:0,"N/A":0};
for (const {r,item:m,scale} of metrics) {
  const pair=[m.a,m.b];
  const key=pair.includes("Unknown")?"Unknown":m.basis==="Review"?"Review":pair.includes("N/A")?"N/A":
            m.a===m.b?"Same":"Different";
  expected[key]++;
  const got=cell(view,"F"+r).values[0][0];
  if(got!==key) throw Error("Comparison mismatch at "+m.id+" ("+got+" vs "+key+")");
  if(m.kind!=="text") {
    const gap=cell(view,"E"+r).values[0][0];
    if(key==="Same" || key==="Different") {
      const direct=(m.b-m.a)*(m.kind==="rate"?100:1);
      const target=scale===undefined?direct:Number(direct.toFixed(Math.max(0,scale-(m.kind==="rate"?2:0))));
      if(!Number.isFinite(gap) || !Number.isFinite(target) || (target!==0 && gap===0) ||
         Math.abs(target-gap)>Math.abs(target)*1e-12) throw Error("Check gap or rescale "+m.id);
    } else if(gap!=="" && gap!==null) throw Error("Unexpected gap at "+m.id);
  }
}
const need=[metrics.length,expected.Same+expected.Different,...Object.values(expected)];
if (summary.some((v,i)=>v!==need[i])) throw Error("Summary mismatch "+JSON.stringify({summary,need}));
if (previews) {
  await fs.mkdir(previews,{recursive:true});
  const render = async (s,range,name)=>{
    const img = await wb.render({sheetName:s.name,range,format:"png",scale:1.1});
    await fs.writeFile(path.join(previews,name+".png"), new Uint8Array(await img.arrayBuffer()),{flag:"wx"});
  };
  await render(view,"A1:H"+Math.min(23,last),"compare");
  await render(view,"J"+H+":L"+Math.min(H+11,last),"evidence");
  await render(map,"A1:I"+Math.min(18,end),"index");
  await fs.writeFile(path.join(previews,"inspection.txt"),table.ndjson+"\n"+errors.ndjson,{flag:"wx"});
}
const result = await SpreadsheetFile.exportXlsx(wb);
await result.save(output);
console.log(JSON.stringify({compared:summary[1],counts:expected}));
