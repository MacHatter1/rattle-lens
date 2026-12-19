(() => {
"use strict"
const $ = id => document.getElementById(id)
const all = selector => [...document.querySelectorAll(selector)]
const compact = matchMedia("(max-width:960px)")
const stage = document.querySelector(".stage")
const root = document.querySelector("main")
const svgNS = "http://www.w3.org/2000/svg"
const shapes = {
  package:"M12 3 2.8 8v9l9.2 5 9.2-5V8L12 3Zm0 10L3 8m9 5 9-5m-9 5v9M7.5 5.5l9.2 5",
  down:"m6 9 6 6 6-6", right:"m9 5 7 7-7 7", search:"M17.5 10.5a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM16 16l5.2 5.2",
  document:"M5 2.8h9l5 5V21H5V2.8Zm9 0V8h5M9 12h6m-6 4h6",
  folder:"M2.5 6q0-1.5 1.6-1.5H10l2 2h8q1.5 0 1.5 1.5v10q0 1.5-1.5 1.5H4q-1.5 0-1.5-1.5V6Zm0 4h19",
  code:"m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
  save:"M12 3v12m-5-5 5 5 5-5M3 15v5h18v-5",
  list:"M8 6h13M8 12h13M8 18h13M3 6h.2M3 12h.2M3 18h.2",
  map:"M3 3h6v5H3zM15 16h6v5h-6zM15 3h6v5h-6ZM9 5.5h6m-9 3v7a3 3 0 0 0 3 3h6",
  impact:"M12 21.5A9.5 9.5 0 1 1 21.5 12m-4.7 0a4.8 4.8 0 1 0-4.8 4.8M12 12l9 9m-5.5 0H21v-5.5",
  trust:"m12 2 9 4v5q0 6-9 11-9-5-9-11V6Zm0 5v5m0 4v.2",
  back:"M20 12H4m7-7-7 7 7 7", forward:"M4 12h16m-7-7 7 7-7 7",
  minus:"M5 12h14", plus:"M5 12h14M12 5v14", fit:"M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5",
  info:"M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 11v5m0-9v.1",
  close:"M5 5l14 14M19 5 5 19",
  function:"M4 12h10M5 20h2q2 0 3-5l2-7q1-4 3-4h2M15 14l5 6m0-6-5 6",
  spec:"M5 3h14v18H5zM9 8h6m-6 4h6m-6 4h4",
  proof:"m12 2 9 10-9 10-9-10 9-10Zm-3.8 10 2.5 2.5 5-5",
  build:"m12 3 10 17H2L12 3Zm0 6v5m0 3v.1", lemma:"M5 4h14v16H5zm4 4h6m-6 4h4",
}
function el(tag, cls, content) {
  const node = document.createElement(tag)
  if (cls) node.className = cls
  if (content !== undefined) node.textContent = String(content)
  return node
}
function svg(tag, values) {
  const n = document.createElementNS(svgNS, tag)
  for (const [key,value] of Object.entries(values)) n.setAttribute(key, value)
  return n
}
function icon(name) {
  const container = el("i")
  const drawing = svg("svg", {viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":1.8,
    "stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true"})
  drawing.append(svg("path",{d:shapes[name]}))
  container.append(drawing)
  return container
}
function button(label, cls, handler, symbol) {
  const node = el("button",cls)
  if (symbol) node.append(icon(symbol))
  if (label) node.append(label)
  node.addEventListener("click", handler)
  return node
}
const kindNames = {function:"Function",spec:"Specification",proof:"Proof",lemma:"Lemma",build:"Build setting"}
const edgeNames = {call:"Calls",spec:"Spec",logic:"References",proof:"Proof",tactic:"Available",exclusion:"Excluded",allow:"Allowed"}
const glyphs = {function:"ƒ",spec:"S",proof:"P",build:"!",lemma:"L"}
const glyph = item => {
  const n = el("i","glyph "+item.kind,glyphs[item.kind])
  n.setAttribute("aria-hidden","true")
  return n
}
const count = n => el("span","count",n.toLocaleString("en-US"))
const locate = item => item.path + ":" + item.line
const titleFor = item => kindNames[item.kind] + " " + item.name
const show = (n,on) => n.hidden = !on
const pressed = (node,yes) => node.setAttribute("aria-pressed",String(yes))
const byID = id => data.items[id]
const hasClauses = item => item.clauses.some(c => c.kind !== "prove")
const heading = (text, amount) => {
  const node = el("h3","",text)
  if (amount !== undefined) node.append(count(amount))
  return node
}
const views = all("[data-view]")
const panes = all("#panes button")
const snapshots = JSON.parse($("snapshots").textContent)
let data, incoming, outgoing, selected, history, cursor, view, direction, limit, zoom
const size = n => n.toLocaleString("en-US")
all("i[data-icon]").forEach(i => i.append(...icon(i.dataset.icon).childNodes))
for (const id of ["evidence","open"]) $(id).title=$(id).querySelector("span").textContent
function activate(index, initial) {
  data = snapshots[index]
  incoming = data.items.map(() => [])
  outgoing = data.items.map(() => [])
  for (const e of data.edges) {
    incoming[e.to].push(e)
    outgoing[e.from].push(e)
  }
  $("project").value = String(index)
  selected = initial ?? data.focus
  cursor = 0
  history = [selected]
  limit = 150
  view = "map"
  zoom = 1
  direction = "in"
  $("search").value = ""
  $("kind").value = ""
  const stats = data.summary
  $("trustCount").textContent = size(stats.flags)
  $("trustCount").classList.toggle("on", stats.flags > 0)
  $("artifactCount").textContent = data.artifacts.length
  $("summary").textContent = size(stats.functions)+" functions   ·   "+size(stats.contracts)+" with clauses   ·   "+size(stats.links)+" links"
  $("digest").textContent = "SHA-256 " + data.source_sha256.slice(0,9)
  document.title = data.name + " · Boomslang · Rattle Lens"
  pane("workspace")
  refresh()
}
function pane(name) {
  root.dataset.pane = name
  for (const b of panes) pressed(b,b.dataset.pane === name)
  if (name === "workspace" && view === "map" && byID(selected)) draw()
}
function navigate(id, add=true) {
  if (id === selected && add && root.dataset.pane === "workspace" && view === "map") {
    if (compact.matches) pane("inspector")
    else sourceModal(byID(id))
    return
  }
  if (id !== selected && add) {
    history = history.slice(0,cursor+1)
    history.push(id)
    cursor++
  }
  selected = id
  view = "map"
  pane("workspace")
  refresh()
  $("announce").textContent = "Selected " + titleFor(byID(id))
}
function refresh() {
  $("back").disabled = cursor === 0
  $("forward").disabled = cursor+1 === history.length
  listItems(true)
  inspect()
  switchView(view)
}
function switchView(key) {
  view = key
  for (const b of views) {
    pressed(b,b.dataset.view === key)
    show($(b.dataset.view), b.dataset.view === key)
  }
  if (key === "map") draw()
  if (key === "impact") impact()
  if (key === "trust") trust()
}
function listItems(reveal=false) {
  const result = $("results")
  const oldScroll = result.scrollTop
  const kind = $("kind").value
  const q = $("search").value.toLowerCase().trim()
  const filtered = data.items.filter(item => {
    if (kind === "flags" && !item.flags.length) return false
    if ((kind === "missing" || kind === "clauses") && (item.kind !== "function" || (kind === "missing") === hasClauses(item))) return false
    if (kind && kindNames[kind] && item.kind !== kind) return false
    return !q || [item.qualified,item.path,item.name,item.signature,...item.clauses.map(c=>c.text),...item.flags.map(f=>f.label)]
      .some(s => s.toLowerCase().includes(q))
  })
  filtered.sort((a,b) => Number(b.kind==="function")-Number(a.kind==="function") || a.path.localeCompare(b.path) || a.line-b.line)
  $("matches").textContent = size(filtered.length)
  result.replaceChildren()
  if (!filtered.length) {
    const empty = el("div","no-results","No matching symbols")
    empty.append(button("Clear filters","more",()=>{
      $("kind").value = ""
      $("search").value = ""
      listItems()
      $("search").focus()
    }))
    result.append(empty)
    return
  }
  const groups = new Map()
  let visible
  const slice = filtered.slice(0,limit)
  if (reveal && !slice.includes(byID(selected)) && filtered.includes(byID(selected))) slice.unshift(byID(selected))
  for (const item of slice) {
    let group = groups.get(item.path)
    if (!group) {
      const name = item.kind==="function" ? item.crate : item.path.split("/").slice(-2).join("/")
      group = el("div","group")
      group.title = item.path
      const caption = el("div","group-name")
      caption.append(icon("folder"),el("span","ell",name))
      group.append(caption)
      groups.set(item.path,group)
      result.append(group)
    }
    const b = button("","result",()=>navigate(item.id))
    b.title = item.qualified + " · " + locate(item)
    b.append(el("span","sr",kindNames[item.kind]+" "))
    b.append(glyph(item),el("span","ell",item.name))
    if (item.flags.length) {
      const mark = icon("build")
      mark.className = "has-marker"
      b.append(mark)
    }
    if (item.id === selected) {
      b.setAttribute("aria-current","true")
      visible = b
    }
    group.append(b)
  }
  if (filtered.length>limit) result.append(button("Show more","more",()=>{ limit+=150; listItems() }))
  result.scrollTop = oldScroll
  if (reveal && visible) visible.scrollIntoView({block:"nearest"})
}
function ordered(edges) {
  const rank = ["call","spec","logic","proof","tactic","allow","exclusion"]
  return edges.slice().sort((a,b)=>rank.indexOf(a.kind)-rank.indexOf(b.kind))
}
function draw() {
  if (view !== "map" || !stage.clientWidth) return
  const graph = $("graph")
  const active = byID(selected)
  graph.replaceChildren()
  if (!active) {
    graph.append(el("p","no-results","No declarations found. See Trust for project information."))
    return
  }
  const w = stage.clientWidth, h = stage.clientHeight
  const vertical = w < 565
  const left = ordered(incoming[selected]).slice(0,30)
  const right = ordered(outgoing[selected]).slice(0,30)
  const multiplier = zoom
  const cardWidth = vertical ? Math.max(137,Math.min(190,(w-58)/2)) : Math.max(138,Math.min(200,(w-40)/3.78))
  const cardHeight = vertical ? 56 : 70
  const gap = vertical ? 10 : 19
  const stride = cardHeight+gap
  const perRow = vertical ? 2 : 1
  const extent = edges => Math.ceil(edges.length / perRow)*stride
  const contentHeight = vertical ? 130+cardHeight+extent(left)+extent(right) : Math.max(extent(left),extent(right),cardHeight)+100
  const width = Math.max(w/zoom,vertical?2*cardWidth+46:cardWidth*3+146)
  const height = Math.max(h/zoom,contentHeight)
  const cx=width/2
  const top = (height-contentHeight)/2
  const cy=vertical ? top+extent(left)+65+cardHeight/2 : (height+28)/2
  const toPx = value => value*multiplier+"px"
  graph.style.setProperty("--scale",multiplier)
  graph.style.width = toPx(width)
  graph.style.height = toPx(height)
  const canvas = svg("svg", {viewBox:"0 0 "+width+" "+height,width:width*multiplier,height:height*multiplier,"aria-hidden":"true"})
  graph.append(canvas)
  function place(node,x,y,wide=cardWidth,tall=cardHeight) {
    Object.assign(node.style,{width:toPx(wide),height:toPx(tall),left:toPx(x-wide/2),top:toPx(y-tall/2)})
    graph.append(node)
  }
  function label(text,x,y) {
    place(el("div","graph-label eyebrow",text),x,y,Math.max(cardWidth,135),16)
  }
  function card(item,x,y,e,center=false) {
    const b=button("","node "+item.kind+(center?" center":"")+(item.flags.length?" flagged":""),()=>navigate(item.id))
    const text = item.kind === "spec" ? "Spec" : item.name === "default_tactic" ? "Tactic" : kindNames[item.kind]
    const caption = el("div","node-type")
    caption.append(icon(item.flags.length?"build":item.kind),text)
    if (e && e.count>1) caption.append(el("strong","","×"+e.count))
    if (center) b.setAttribute("aria-current","true")
    if (center) b.setAttribute("aria-description","Show details")
    b.title = item.qualified + (e?" · "+e.basis:" · View source")
    const name=el("span","node-name ell",item.name)
    b.append(caption,name)
    if (center) b.append(el("span","sr"," · Show details"))
    b.style.paddingInline=toPx(vertical?10:Math.max(9,cardWidth/12))
    place(b,x,y)
  }
  function color(e) {
    return {call:"#8670cc",spec:"#16876f",logic:"#16876f",proof:"#b77919",tactic:"#b77919",
      exclusion:"#bd5524",allow:"#bd5524"}[e.kind]
  }
  function wire(e, x, y, direction) {
    const sign = direction==="in"?-1:1
    let x1,x2,y1,y2,d
    if (vertical) {
      x1=cx
      y1=cy+sign*cardHeight/2
      x2=x+(cx>x ? 1:-1)*cardWidth/2
      y2=y
      if (x===cx) {
        x2=x
        y2=y-sign*cardHeight/2
        d="M"+x1+" "+y1+"V"+y2
      } else {
        d="M"+x1+" "+y1+"V"+(y2-8*sign)+"Q"+x1+" "+y2+" "+(x1+(x<x1?-8:8))+" "+y2+"H"+x2
      }
    } else {
      x1=cx+sign*cardWidth/2
      x2=x-sign*cardWidth/2
      y1=cy
      y2=y
      const a=x1+(x2-x1)*.53,b=x2-(x2-x1)*.53
      d="M"+x1+" "+y1+"C"+a+" "+y1+" "+b+" "+y2+" "+x2+" "+y2
    }
    const stroke = color(e)
    const dashed = e.kind==="call"?"none":e.kind==="spec"||e.kind==="logic"?"6 4":"1 4"
    const wirePath = svg("path",{d,fill:"none",stroke,"stroke-width":1.85,"stroke-dasharray":dashed,"stroke-linecap":"round"})
    canvas.append(wirePath,svg("circle",{cx:x2,cy:y2,r:4,fill:stroke}))
  }
  function column(edges,direction) {
    const inwards=direction==="in"
    const colCenter = vertical?cx:cx+(inwards?-1:1)*(width-cardWidth-48)/2
    const text = inwards ? "Used by" : "Depends on"
    const actual = (inwards?incoming:outgoing)[selected].length
    const amount = actual>edges.length?edges.length+"/"+actual:actual
    if (!vertical) {
      label(text+" · "+amount,colCenter,top+27)
      if (!edges.length) place(el("span","graph-empty","No local links"),colCenter,cy,cardWidth,18)
    } else {
      label(text+" · "+amount,cx,inwards?top+15:cy+cardHeight/2+29)
    }
    edges.forEach((edge,index)=>{
      const single = edges.length===1
      const x=vertical ? single?cx:cx+(index%2===0?-1:1)*(cardWidth/2+14) : colCenter
      const y=vertical
        ? (inwards ? top+38 : cy+cardHeight/2+51) + cardHeight/2+Math.floor(index/2)*stride
        : cy+(index-(edges.length-1)/2)*stride
      const target=byID(inwards?edge.from:edge.to)
      wire(edge,x,y,direction)
      card(target,x,y,edge)
    })
  }
  column(left,"in")
  column(right,"out")
  if (!vertical) label("Selected",cx,top+27)
  card(active,cx,cy,null,true)
  $("reset").textContent = Math.round(zoom*100)+"%"
  $("reset").setAttribute("aria-label", "Reset zoom · "+$("reset").textContent)
  $("minus").disabled=zoom<=.55
  $("plus").disabled=zoom>=1.65
  stage.classList.toggle("movable",graph.offsetWidth>w+1||graph.offsetHeight>h+1)
  stage.scrollLeft=(graph.offsetWidth-w)/2
  stage.scrollTop=Math.max(0,cy*zoom-h/2)
  if (Math.abs(graph.offsetHeight-h)<20) stage.scrollTop=0
  $("fit").onclick=()=>{ zoom=Math.max(.55,Math.min(1,h/contentHeight,w/(vertical?2*cardWidth+46:3*cardWidth+146))); draw() }
}
function codeBlock(text,contract=false) {
  const pre=el("pre","code"+(contract?" contract":""))
  const parts=text.split(/(\b(?:unsafe|async|pub|fn|requires|ensures|panics_only_if|always|total_if|canceled|spec|prove|u8|u16|u32|u64|usize|bool|i32|i64)\b)/g)
  for (let i=0;i<parts.length;i++) {
    const part=parts[i]
    if (i%2) pre.append(el("span",/^(?:[ui]\d|usize|bool)/.test(part)?"datatype":"keyword",part))
    else pre.append(part)
  }
  return pre
}
function showEdges(parent, edges, title, key) {
  if (!edges.length) return
  const group=el("section")
  group.append(heading(title,edges.length))
  const list=el("div","links")
  let offset=0
  const chunk=()=>{
    const end=Math.min(edges.length,offset+60)
    for (; offset<end;offset++) {
      const e = edges[offset]
      const target = byID(e[key])
      const b=button("","link",()=>navigate(target.id))
      const repeat=e.count>1?" ×"+e.count:""
      b.title=e.basis+" · "+locate(target)
      b.append(glyph(target),el("code","ell",target.name),el("small","",edgeNames[e.kind]+repeat))
      list.append(b)
    }
    if (offset<edges.length) {
      const b=button("Show more","more",()=>{b.remove();chunk()})
      list.append(b)
    }
  }
  chunk()
  group.append(list)
  parent.append(group)
}
function inspect() {
  const item=byID(selected), side=$("inspector")
  side.replaceChildren()
  side.scrollTop=0
  if (!item) {
    side.append(el("p","no-results","No selected symbol"))
    return
  }
  const top = el("section",item.kind)
  const kind = el("div","category")
  kind.append(icon(item.kind),kindNames[item.kind]+" · "+(item.kind==="function"?"Rattle":item.kind==="build"?"Project":"AnTT"))
  const path=button("","path",()=>sourceModal(item),"document")
  path.append(el("span","",locate(item)))
  top.append(kind,el("h2","symbol-name",item.name),path)
  if (item.attrs.length) {
    const attrs=el("div","attrs")
    for (const name of item.attrs) attrs.append(el("span","",name))
    top.append(attrs)
  }
  for (const flag of item.flags) {
    const note=el("div","warning")
    note.append(el("strong","",flag.label),flag.detail)
    top.append(note)
  }
  side.append(top)
  const definition=el("section")
  const sig=item.signature.trim().replace(/\n\s*/g," ").replace(/,\s*\)/g,")")
  definition.append(heading(item.kind==="function"?"Signature":"Declaration"), codeBlock(sig))
  if (item.kind==="function") {
    const clauses=item.clauses.filter(c=>c.kind!=="prove")
    const title=heading("Contract",clauses.length)
    title.style.marginTop="20px"
    definition.append(title)
    if (!clauses.length) definition.append(el("p","note","No explicit clauses in this declaration. Language defaults may still apply."))
    for (const c of clauses) definition.append(codeBlock(c.text,true))
    const inline=item.clauses.filter(c=>c.kind==="prove")
    if (inline.length) {
      const title=heading("Inline goals",inline.length)
      title.style.marginTop="20px"
      definition.append(title)
      for (const c of inline) definition.append(codeBlock(c.text))
    }
  }
  definition.append(button("View source","outline button-block",()=>sourceModal(item),"code"))
  side.append(definition)
  showEdges(side,ordered(outgoing[selected]),"Depends on","to")
  showEdges(side,ordered(incoming[selected]),"Used by","from")
  const foot=el("section","explain")
  foot.textContent="Links are inferred from source. A matching proof name or default tactic cannot establish that a proof ran."
  side.append(foot)
}
function dataRow(item, primary, secondary, click=()=>navigate(item.id)) {
  const row=button("","data-row "+item.kind,click)
  const content=el("span")
  content.append(el("strong","",primary),el("small","",secondary))
  row.append(glyph(item),content,icon("right"))
  return row
}
function impact() {
  const sheet=$("impact")
  sheet.replaceChildren()
  sheet.scrollTop=0
  const active = byID(selected)
  if (!active) {sheet.append(el("p","note","No symbol selected."));return}
  const reverse = direction==="in"
  const toggle = el("div","segment")
  for (const [dir,text] of [["in","Used by"],["out","Depends on"]]) {
    const btn = button(text,"",()=>{direction=dir;impact()})
    pressed(btn,dir===direction)
    toggle.append(btn)
  }
  sheet.append(el("h2","",active.name),
    el("p","note",reverse?"Follow direct and indirect users of this symbol. Select a row to inspect it on the map.":
      "Follow dependencies through calls, specifications, explicit proof links and build settings."),
    toggle)
  const queue = [selected], parent = new Map([[selected,null]]), depths = new Map([[selected,0]])
  for (let i=0;i<queue.length;i++) {
    const id=queue[i]
    for (const e of (reverse?incoming:outgoing)[id]) {
      if (e.kind==="tactic") continue
      const other=reverse?e.from:e.to
      if (parent.has(other)) continue
      parent.set(other,id)
      depths.set(other,depths.get(id)+1)
      queue.push(other)
    }
  }
  const table=el("div","table")
  let start=1
  const more=button("Show more","more",()=>renderRows())
  function renderRows() {
    const end=Math.min(start+100,queue.length)
    for (;start<end;start++) {
      const id=queue[start]
      const path=[]
      let step=id
      while (step!==null && path.length<9) {
        path.push(byID(step).name)
        step=parent.get(step)
      }
      if (step!==null) path.push("…")
      const crumb=(reverse?path:path.reverse()).join(" → ")
      const depth=depths.get(id)
      const row=dataRow(byID(id),byID(id).name+" · "+(depth===1?"Direct":depth+" steps"),crumb)
      row.title=byID(id).qualified
      table.append(row)
    }
    show(more,start<queue.length)
  }
  sheet.append(heading(reverse?"Potentially affected":"Reachable symbols",queue.length-1))
  if (queue.length>1) {sheet.append(table,more);renderRows()}
  else sheet.append(el("p","note","No local paths found in this direction."))
  sheet.append(heading("How to read a path"),el("p","note","Each row shows one shortest path in the source map. Tactic availability is omitted. The compiler may use different dependencies."))
}
function trust() {
  const sheet=$("trust")
  sheet.replaceChildren()
  sheet.scrollTop=0
  sheet.append(el("h2","","Trust review"),
    el("p","note","Review declared assumptions, exclusions and open proof text. These source markers do not determine the outcome of a build."),
    heading("Source markers",data.summary.flags))
  const table=el("div","table")
  for (const item of data.items) for (const flag of item.flags) {
    const b=dataRow(item,flag.label+" · "+item.name,flag.detail+" "+item.path+":"+flag.line)
    b.classList.add("flagged")
    table.append(b)
  }
  if (table.childElementCount) sheet.append(table)
  else sheet.append(el("p","note","No recognized markers in this snapshot. External dependencies and generated code still need review."))
  if (data.targets.length) {
    sheet.append(heading("Build targets",data.targets.length))
    const targets=el("div","table")
    for (const target of data.targets) {
      const file={...target,kind:"build",end:target.line,qualified:target.name}
      const deps = target.dependencies.length ? target.dependencies.join(" · ") : "No literal deps listed"
      targets.append(dataRow(file,target.name, target.rule+" · "+deps,()=>sourceModal(file)))
    }
    sheet.append(targets)
  }
  if (data.warnings.length) {
    sheet.append(heading("Scan warnings",data.warnings.length))
    for (const w of data.warnings) sheet.append(el("p","warning",w))
  }
  sheet.append(heading("Compiler evidence",data.artifacts.length),
    el("p","note","Artifacts stay separate from the source graph. Inspect the raw log and the toolchain assumptions before relying on a result."),
    button("Inspect evidence","outline button-block",evidenceModal,"document"))
}
function modal(title,kind="") {
  const dialog=$("dialog")
  dialog.className=kind
  $("dialogTitle").textContent = title
  const body = $("modalBody")
  body.replaceChildren()
  if (!dialog.open) dialog.showModal()
  body.scrollTop=0
  return body
}
function sourceModal(item) {
  const body=modal(item.path,"source")
  const lines=data.sources[item.path].text.split("\n")
  const jump=el("div","jump")
  const fileItems=data.items.filter(i=>i.path===item.path)
  const select=el("select")
  select.setAttribute("aria-label","Jump to symbol")
  select.append(new Option("Jump to symbol",""))
  for (const sym of fileItems) select.append(new Option(sym.name+" · "+sym.line,sym.id))
  if (item.id!==undefined) select.value=String(item.id)
  select.onchange=()=>{if (select.value!=="") sourceModal(byID(Number(select.value)))}
  jump.append(select,button("On map","",()=>{
    $("dialog").close()
    if (item.id===selected) {switchView("map");pane("workspace")}
    else navigate(item.id)
  },"map"))
  show(jump.lastElementChild,item.id!==undefined)
  body.append(jump)
  const chunk=500
  let top=Math.max(0,item.line-1-100)
  let bottom=Math.min(lines.length,top+chunk)
  const code=el("div")
  const before=button("Load preceding lines","more",()=>{
    const old=code.offsetHeight
    top=Math.max(0,top-chunk)
    render()
    body.scrollTop+=code.offsetHeight-old
  })
  const after=button("Load following lines","more",()=>{
    bottom=Math.min(lines.length,bottom+chunk)
    render()
  })
  body.append(before,code,after)
  function render() {
    code.replaceChildren()
    for (let index=top;index<bottom;index++) {
      const line = index+1
      const row=el("pre",line>=item.line && line<=item.end?"highlight":"")
      row.append(el("span","ln",line),lines[index]||" ")
      code.append(row)
    }
    show(before,top>0)
    show(after,bottom<lines.length)
  }
  render()
  const match=code.querySelector(".highlight")
  if (match && match.getBoundingClientRect().top>body.getBoundingClientRect().top+body.clientHeight*.56)
    body.scrollTop+=match.getBoundingClientRect().top-body.getBoundingClientRect().top-68
}
function evidenceModal() {
  const body=modal("Compiler evidence")
  body.append(heading("Source snapshot"),
    el("p","",data.name+" · "+data.summary.files+" files. This map was inferred without invoking Rattle."),
    el("p","digest-text","SHA-256  "+data.source_sha256))
  body.append(heading("Attached artifacts",data.artifacts.length))
  if (!data.artifacts.length) {
    body.append(el("p","","No build log or verdict artifact is attached. The graph makes no claim that any proof passed."),
      el("pre","code","rattle-lens . --build-log build.log --html lens.html"),
      el("p","","Use --axioms for a text .verdict.axioms file. Use --evidence-for with the source digest recorded at build time."))
  } else {
    body.append(el("p","",data.evidence_for?
      "The supplied digest matches this scan. Lens cannot authenticate artifact contents, target selection or build settings.":
      "No source digest was supplied for these artifacts. They may describe different files or earlier revisions."))
    for (const artifact of data.artifacts) {
      body.append(heading(artifact.name),el("p","digest-text","SHA-256  "+artifact.sha256))
      for (const row of artifact.observations.slice(0,24))
        body.append(el("p","",row.kind+" · Line "+row.line),el("pre","code",row.text))
      if (artifact.observations.length>24) body.append(el("p","","Showing 24 observations. See the full text below."))
      const details=el("details")
      details.append(el("summary","","Read artifact text"),el("pre","code",artifact.text || "(empty file)"))
      body.append(details)
    }
  }
  body.append(heading("Scope"),el("p","","A successful build message can come from a partial or unproved build. Even a verified program depends on its toolchain and environment. Check the original run before drawing conclusions."))
}
function about() {
  const body=modal("Reading this map")
  const missing=Object.entries(data.unresolved).map(([name,total])=>name+" "+size(total)).join(" · ")
  body.append(heading("Follow the links"),
    el("p","","Select a symbol in the map to focus it. Select the center symbol for source. The outer columns show up to 30 links per side. The detail panel lists all direct links. Repetition counts refer to matching spellings."),
    el("p","","Purple lines indicate calls. Green dashes connect contracts and AnTT definitions. Gold dots indicate proof names or an available tactic. Orange dots mark a build exclusion or a declared allowance."),
    heading("What was inferred"),
    el("p","","These links use names in the source. They may miss method dispatch, imports, generic code and generated proof goals. A default tactic may be unused. The Impact view follows potential paths and excludes tactic availability."),
    el("p","",missing?"Unlinked reference counts · "+missing:"No unresolved reference candidates were recorded."),
    heading("What was read"),
    el("p","",data.summary.files+" files · "+data.summary.items+" symbols · "+data.summary.clauses+" written clauses. An unannotated function can still have implicit requirements. Files can include inactive code."),
    el("p","","Use Trust to inspect foreign contracts, build exclusions and scanner warnings. Use Evidence to read attached build records. Rattle Lens never executes source files or verifies proofs."),
    button("Inspect evidence","outline",evidenceModal,"document"))
}
function validate(record) {
  const assert = ok => { if (!ok) throw Error("This file is not a supported Rattle Lens snapshot.") }
  const string = s => typeof s==="string"
  const list = (a,fn) => Array.isArray(a)&&a.every(fn)
  const natural = n => Number.isSafeInteger(n) && n>=0
  const object = d => d!==null && typeof d==="object" && !Array.isArray(d)
  const hash = s => string(s) && /^[0-9a-f]{64}$/.test(s)
  const has = (d,key) => Object.prototype.hasOwnProperty.call(d,key)
  assert(object(record) && record.schema==="rattle-lens/1" && string(record.name) && hash(record.source_sha256))
  assert(!record.compiler_invoked && (record.evidence_for===null || record.evidence_for===record.source_sha256))
  assert(object(record.summary) && object(record.sources) && object(record.unresolved))
  assert(["files","functions","contracts","clauses","items","flags","links"].every(k=>natural(record.summary[k])))
  assert(Object.values(record.sources).every(s=>object(s) && string(s.text) && hash(s.sha256)))
  assert(Object.values(record.unresolved).every(natural) && list(record.warnings,string))
  const point = s => object(s) && string(s.path) && has(record.sources,s.path) && natural(s.line) && s.line>0
  assert(list(record.items,(i,id)=>point(i) && i.id===id && has(kindNames,i.kind) && natural(i.end) && i.end>=i.line &&
    [i.name,i.qualified,i.signature,i.crate,i.kind].every(string) && list(i.attrs,string) &&
    list(i.flags,f=>object(f)&&string(f.label)&&string(f.detail)&&natural(f.line)) &&
    list(i.clauses,c=>object(c)&&string(c.kind)&&string(c.text)&&natural(c.line))))
  const validId=id=>natural(id)&&id<record.items.length
  assert((!record.items.length&&record.focus===null)||validId(record.focus))
  assert(list(record.edges,e=>object(e)&&validId(e.from)&&validId(e.to)&&string(e.kind)&&has(edgeNames,e.kind)&&
    natural(e.line)&&string(e.basis)&&natural(e.count)))
  assert(list(record.targets,t=>point(t)&&string(t.name)&&string(t.rule)&&list(t.dependencies,string)))
  assert(list(record.artifacts,a=>object(a)&&string(a.name)&&string(a.text)&&hash(a.sha256)&&
    list(a.observations,o=>object(o)&&natural(o.line)&&string(o.text)&&string(o.kind))))
  assert(record.summary.items===record.items.length && record.summary.files===Object.keys(record.sources).length &&
    record.summary.links===record.edges.length && record.summary.flags===record.items.reduce((n,i)=>n+i.flags.length,0))
}
function projectOptions() {
  $("project").replaceChildren(...snapshots.map((snapshot,i)=>new Option(snapshot.name,i)))
  $("project").disabled=snapshots.length===1
}
function openScan() {
  const body=modal("Open a local scan")
  const input=el("input")
  input.type="file"
  input.accept=".json,application/json"
  input.setAttribute("aria-label","Choose a scan JSON")
  const error=el("p","warning")
  error.setAttribute("role","alert")
  error.hidden=true
  body.append(el("p","","Run the CLI on a project directory. Choose the resulting JSON file to add it to this session."),
    el("pre","code","python3 -m rattle_lens path/to/project --json map.json"),
    el("p","","The file stays in this browser. Each snapshot includes source code and any supplied build logs. Check the contents before sharing."),
    input,error)
  input.onchange=async()=>{
    const file=input.files[0]
    if (!file) return
    try {
      if (file.size>64*1024*1024) throw Error("Choose a JSON file under 64 MiB, or generate HTML with --html.")
      const scan=JSON.parse(await file.text())
      validate(scan)
      snapshots.push(scan)
      projectOptions()
      $("dialog").close()
      activate(snapshots.length-1)
    } catch {
      error.textContent="Cannot read this scan. Choose a Rattle Lens JSON file of up to 64 MiB."
      error.hidden=false
    }
  }
}
function download() {
  const payload=JSON.stringify({...data,focus:selected},null,2)+"\n"
  const file=new Blob([payload],{type:"application/json"})
  const link=el("a")
  link.href=URL.createObjectURL(file)
  link.download="rattle-lens.json"
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),5000)
}
$("project").onchange=()=>activate(Number($("project").value))
$("kind").onchange=$("search").oninput=()=>{limit=150; $("results").scrollTop=0;listItems()}
$("back").onclick=()=>navigate(history[--cursor],false)
$("forward").onclick=()=>navigate(history[++cursor],false)
$("plus").onclick=()=>{zoom=Math.min(1.65,zoom+.1);draw()}
$("minus").onclick=()=>{zoom=Math.max(.55,zoom-.1);draw()}
$("reset").onclick=()=>{zoom=1;draw()}
$("open").onclick=openScan
$("download").onclick=download
$("evidence").onclick=$("digest").onclick=evidenceModal
$("about").onclick=about
$("close").onclick=()=>$("dialog").close()
for (const b of views) b.onclick=()=>switchView(b.dataset.view)
for (const b of panes) b.onclick=()=>pane(b.dataset.pane)
document.addEventListener("keydown",event=>{
  if (event.key==="/" && !event.metaKey && !event.ctrlKey && !event.altKey && !$("dialog").open &&
      !["INPUT","TEXTAREA","SELECT"].includes(event.target.tagName)) {
    event.preventDefault()
    pane("symbols")
    $("search").focus()
  }
})
let drag=null
stage.addEventListener("pointerdown",e=>{
  if (e.pointerType!=="mouse" || e.button!==0 || e.target.closest("button")) return
  drag={x:stage.scrollLeft+e.clientX,y:stage.scrollTop+e.clientY}
  stage.setPointerCapture(e.pointerId)
  stage.classList.add("dragging")
})
stage.addEventListener("pointermove",e=>{
  if (drag) {stage.scrollLeft=drag.x-e.clientX;stage.scrollTop=drag.y-e.clientY}
})
stage.addEventListener("lostpointercapture",()=>{drag=null;stage.classList.remove("dragging")})
projectOptions()
activate(0)
new ResizeObserver(()=>draw()).observe(stage)
})()
