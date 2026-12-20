// Your header details come from config.json in the project folder (copy config.example.json to start).
const _fs = require("fs"), _path = require("path");
const _cfg = ["config.json", "config.example.json"].map(f => _path.join(__dirname, "..", f)).find(f => _fs.existsSync(f));
const ME = _cfg ? JSON.parse(_fs.readFileSync(_cfg, "utf8")) : {};
// Builds cover letter .docx files from a letters JSON (then convert to PDF with LibreOffice; keep only the PDF).
// Usage: node build_cover_letters.js letters.json OUT_DIR
// letters.json: [{"file":"CoverLetter_acme.docx","date":"December 14, 2026","blocks":[{"t":"paragraph"},{"b":"Bold lead-in.","t":"bullet text"}]}]
const fs = require('fs'), path = require('path');
const { Document, Packer, Paragraph, TextRun, LevelFormat, AlignmentType, BorderStyle } = require('docx');
const FONT = "Arial";
const [, , input, outDir = "."] = process.argv;
const header = () => [
  new Paragraph({ spacing:{after:40}, children:[new TextRun({text:ME.name || "Your Name", bold:true, size:32, font:FONT, color:"1F3864"})]}),
  new Paragraph({ spacing:{after:240}, border:{bottom:{style:BorderStyle.SINGLE,size:6,color:"1F3864",space:6}},
    children:[new TextRun({text:[ME.location, ME.phone, ME.email, ME.linkedin].filter(Boolean).join(" | "), size:19, font:FONT})]}),
];
const P = (t, after=160) => new Paragraph({ spacing:{after}, children:[new TextRun({text:t, size:22, font:FONT})]});
const B = (lead, t) => new Paragraph({ numbering:{reference:"b", level:0}, spacing:{after:100},
  children:[new TextRun({text:lead+" ", bold:true, size:22, font:FONT}), new TextRun({text:t, size:22, font:FONT})]});
const today = new Date().toLocaleDateString("en-CA", {year:"numeric", month:"long", day:"numeric"});
const L = JSON.parse(fs.readFileSync(input, 'utf8'));
Promise.all(L.map(l => {
  const doc = new Document({
    numbering:{config:[{reference:"b", levels:[{level:0, format:LevelFormat.BULLET, text:"•", alignment:AlignmentType.LEFT, style:{paragraph:{indent:{left:540, hanging:270}}}}]}]},
    sections:[{ properties:{ page:{ size:{width:12240,height:15840}, margin:{top:1080,bottom:1080,left:1260,right:1260}}},
      children:[...header(), P(l.date || today, 240), ...l.blocks.map(x => x.b ? B(x.b, x.t) : P(x.t)), P("Sincerely,", 80), P(ME.name || "Your Name", 0)]}]});
  return Packer.toBuffer(doc).then(b => fs.writeFileSync(path.join(outDir, l.file), b));
})).then(() => console.log("built " + L.length));
