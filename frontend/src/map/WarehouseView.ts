// Plan animé de l'entrepôt (PixiJS).
//
// Couches, du fond vers l'avant : sol et étagères (dessinés une fois), jauges de stock, trafic, réservations,
// chemins, camions, humains, robots, enchères et négociations, bulles.
// Le serveur envoie des positions entières ; le mouvement est interpolé ici pour ne jamais « sauter ».

import { Application, Container, Graphics, Text, TextStyle } from "pixi.js";
import { ACTS, CATEGORIES, ROLES, STATES, batteryColor, num } from "../labels";
import { state, update } from "../store";
import type { Cell, Human, Robot, World } from "../types";

const S = 32; // taille d'une case, en unités du plan
const MARGIN = 4.6;
type Box = [number, number, number, number]; // cases ajoutées à gauche et à droite pour dessiner les camions
const FONT = "system-ui, 'Segoe UI', sans-serif";
const MAX_BUBBLES = 9;

const INK = 0xe8edf4;
const ZONES: Record<string, { label: string; color: number; symbols: string; shift?: Cell }> = {
  reception: { label: "Réception", color: 0x9887ef, symbols: "Rr" },
  packing: { label: "Emballage", color: 0xd28e05, symbols: "PoO" },
  shipping: { label: "Expédition", color: 0x00a888, symbols: "X" },
  charging: { label: "Recharge", color: 0xfbd015, symbols: "C" },
  parking: { label: "Garage", color: 0x5b6b80, symbols: "K" },
  maintenance: { label: "Maintenance", color: 0xff8a8a, symbols: "M" },
  quality: { label: "Contrôle qualité", color: 0x8ae0d0, symbols: "Q" },
  rest: { label: "Salle de pause", color: 0x3b4658, symbols: "H" },
};

const center = (v: number): number => (v + 0.5) * S;

function label(text: string, size: number, color = INK, weight: "400" | "600" | "700" = "600"): Text {
  const style = new TextStyle({ fontFamily: FONT, fontSize: size, fill: color, fontWeight: weight });
  return new Text({ text, style, resolution: 3 });
}

interface Token {
  root: Container;
  x: number; // position affichée, en cases
  y: number;
  tx: number; // position réelle
  ty: number;
  loaded: boolean;
}

class RobotToken implements Token {
  root = new Container();
  body = new Graphics();
  gauge = new Graphics();
  name: Text;
  tx: number;
  ty: number;
  loaded = false;
  signature = "";
  data: Robot;

  constructor(
    robot: Robot,
    public x: number,
    public y: number,
  ) {
    this.data = robot;
    this.tx = x;
    this.ty = y;
    this.name = label(robot.id, 14, 0x0b0f16, "700");
    this.name.anchor.set(0.5);
    this.root.addChild(this.body, this.name, this.gauge);
    this.root.eventMode = "static";
    this.root.cursor = "pointer";
  }

  redraw(robot: Robot, selected: boolean): void {
    this.data = robot;
    this.tx = robot.x;
    this.ty = robot.y;
    this.loaded = robot.cargo !== null;
    const signature = `${robot.state}|${Math.round(robot.soc)}|${robot.cargo?.kind}${robot.cargo?.category}|${robot.cargo?.n}|${selected}|${robot.safety}`;
    if (signature === this.signature) return;
    this.signature = signature;
    const color = num(STATES[robot.state]?.color ?? "#8b98a9");
    const r = S * 0.47;
    this.body.clear();
    if (robot.safety) {
      // Robot ralenti ou arrêté par la présence d'un humain : anneau de mise en évidence.
      this.body.circle(0, 0, S * 0.74).stroke({ width: 2.5, color: robot.safety === "stop" ? 0xe5484d : 0xfbb315 });
    }
    if (selected) this.body.circle(0, 0, S * 0.84).stroke({ width: 3, color: 0xffffff, alpha: 0.95 });
    this.body.roundRect(-r, -r, 2 * r, 2 * r, 7).fill(color).stroke({ width: 1.5, color: 0x0b0f16 });
    if (robot.cargo) this.drawCargo(robot);
    this.gauge.clear();
    const width = S * 0.96;
    this.gauge.roundRect(-width / 2, -S * 0.72, width, 7, 2).fill(0x0b0f16);
    this.gauge
      .roundRect(-width / 2 + 1, -S * 0.72 + 1, Math.max(1, ((width - 2) * robot.soc) / 100), 5, 1.5)
      .fill(num(batteryColor(robot.soc)));
  }

  private drawCargo(robot: Robot): void {
    // Icône de la marchandise : caisse (articles), palette (caisse sur lattes) ou colis fermé d'un ruban.
    const cargo = robot.cargo!;
    const fill = cargo.category ? num(CATEGORIES[cargo.category] ?? "#8b98a9") : 0xc99a5b;
    const x = S * 0.26;
    const y = S * 0.2;
    const w = S * 0.38;
    this.body.roundRect(x, y, w, w, 2).fill(fill).stroke({ width: 1.5, color: 0xffffff });
    if (cargo.kind === "palette") this.body.rect(x, y + w + 1, w, 3).fill(0xffffff);
    if (cargo.kind === "colis") this.body.rect(x + w / 2 - 1, y, 2, w).fill(0xffffff);
  }
}

class HumanToken implements Token {
  root = new Container();
  body = new Graphics();
  halo = new Graphics();
  tx: number;
  ty: number;
  loaded = false;
  signature = "";
  data: Human;

  constructor(
    human: Human,
    public x: number,
    public y: number,
  ) {
    this.data = human;
    this.tx = x;
    this.ty = y;
    const name = label(human.id, 12, INK);
    name.anchor.set(0.5, 0);
    name.y = S * 0.42;
    this.root.addChild(this.halo, this.body, name);
    this.root.eventMode = "static";
  }

  redraw(human: Human, halo: [number, number]): void {
    this.data = human;
    this.tx = human.x;
    this.ty = human.y;
    this.loaded = human.cargo !== null;
    const signature = `${human.walking}|${human.cargo?.kind}`;
    if (signature === this.signature) return;
    this.signature = signature;
    const color = num(ROLES[human.role]?.color ?? "#ffd9a0");
    this.halo.clear();
    if (human.walking) {
      // Zones réelles de la couche de sécurité : arrêt au centre, ralentissement autour.
      const slow = (halo[1] + 0.5) * S;
      const stop = (halo[0] + 0.5) * S;
      this.halo.roundRect(-slow, -slow, 2 * slow, 2 * slow, 14).fill({ color: 0xfbb315, alpha: 0.06 });
      this.halo.roundRect(-slow, -slow, 2 * slow, 2 * slow, 14).stroke({ width: 1, color: 0xfbb315, alpha: 0.35 });
      this.halo.roundRect(-stop, -stop, 2 * stop, 2 * stop, 8).fill({ color: 0xe5484d, alpha: 0.13 });
    }
    // Silhouette : tête et épaules, volontairement différente des robots carrés.
    this.body.clear();
    this.body.circle(0, -S * 0.2, S * 0.15).fill(color).stroke({ width: 1, color: 0x0b0f16 });
    this.body.ellipse(0, S * 0.16, S * 0.28, S * 0.2).fill(color).stroke({ width: 1, color: 0x0b0f16 });
    if (human.cargo) this.body.roundRect(S * 0.16, 0, S * 0.3, S * 0.26, 2).fill(0xc99a5b);
  }
}

/** Une vue de l'entrepôt. L'écran partagé en crée deux. */
export class WarehouseView {
  private app = new Application();
  private world = new Container();
  private floor = new Container();
  private fills = new Graphics();
  private heat = new Graphics();
  private reserved = new Graphics();
  private paths = new Graphics();
  private objects = new Graphics();
  private trucks = new Container();
  private people = new Container();
  private fleet = new Container();
  private links = new Graphics();
  private linkTexts = new Container();
  private stems = new Graphics();
  private bubbles = new Container();
  private robots = new Map<string, RobotToken>();
  private humans = new Map<string, HumanToken>();
  private truckTexts = new Map<string, Text>();
  private data: World | null = null;
  // Étiquettes et bulles réutilisées d'une image à l'autre : créer un texte coûte cher.
  private cache = new Map<string, Container>();
  private used = new Set<string>();
  private named: Box[] = [];
  private built = "";
  private hovered: string | null = null;
  private scale = 1;
  private userView = false; // l'utilisateur a déplacé ou zoomé la vue
  private ready = false;
  private destroyed = false;
  private observer: ResizeObserver | null = null;

  constructor(
    private host: HTMLElement,
    private getWorld: () => World | undefined,
    private onRobot: (id: string) => void,
  ) {}

  async start(): Promise<void> {
    await this.app.init({ background: 0x0b0f16, antialias: true, autoDensity: true, resolution: window.devicePixelRatio || 1, resizeTo: this.host });
    if (this.destroyed) {
      this.app.destroy(true);
      return;
    }
    this.host.appendChild(this.app.canvas);
    this.world.addChild(this.floor, this.heat, this.fills, this.reserved, this.paths, this.objects, this.trucks, this.people, this.fleet, this.links, this.linkTexts, this.stems, this.bubbles);
    this.app.stage.addChild(this.world);
    this.installCamera();
    this.observer = new ResizeObserver(() => {
      this.app.resize();
      if (!this.userView) this.fit();
    });
    this.observer.observe(this.host);
    this.ready = true;
    this.refresh();
    this.app.ticker.add((ticker) => this.animate(ticker.deltaMS / 1000));
  }

  destroy(): void {
    this.destroyed = true;
    this.observer?.disconnect();
    if (this.ready) this.app.destroy(true, { children: true });
    this.ready = false;
  }

  // --- Caméra ------------------------------------------------------------------------------------

  private installCamera(): void {
    const canvas = this.app.canvas;
    let drag: { x: number; y: number } | null = null;
    canvas.addEventListener("wheel", (event) => {
      event.preventDefault();
      const factor = Math.exp(-event.deltaY * 0.0012);
      const next = Math.min(4, Math.max(0.15, this.scale * factor));
      const rect = canvas.getBoundingClientRect();
      const px = event.clientX - rect.left;
      const py = event.clientY - rect.top;
      this.world.x = px - ((px - this.world.x) * next) / this.scale;
      this.world.y = py - ((py - this.world.y) * next) / this.scale;
      this.setScale(next);
      this.userView = true;
    }, { passive: false });
    canvas.addEventListener("pointerdown", (event) => (drag = { x: event.clientX, y: event.clientY }));
    window.addEventListener("pointerup", () => (drag = null));
    canvas.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      if (!this.userView && Math.hypot(dx, dy) < 5) return; // un simple clic ne déplace pas la vue
      this.world.x += dx;
      this.world.y += dy;
      drag = { x: event.clientX, y: event.clientY };
      this.userView = true;
    });
    canvas.addEventListener("dblclick", () => this.fit());
  }

  private setScale(scale: number): void {
    this.scale = scale;
    this.world.scale.set(scale);
  }

  /** Cadre tout l'entrepôt. */
  fit(): void {
    const layout = this.data?.info.layout;
    if (!layout) return;
    const { width, height } = this.app.screen;
    const w = (layout.width + 2 * MARGIN) * S;
    const h = (layout.height + 0.8) * S;
    this.setScale(Math.min(width / w, height / h));
    this.world.x = (width - w * this.scale) / 2 + MARGIN * S * this.scale;
    this.world.y = (height - h * this.scale) / 2 + 0.4 * S * this.scale;
    this.userView = false;
  }

  // --- Décor fixe ----------------------------------------------------------------------------------

  private build(world: World): void {
    this.built = `${world.info.scenario}|${world.info.layout.name}|${state.session?.version}`;
    this.floor.removeChildren().forEach((c) => c.destroy());
    [...this.robots.values(), ...this.humans.values()].forEach((t) => t.root.destroy({ children: true }));
    this.robots.clear();
    this.humans.clear();
    const { layout } = world.info;
    const g = new Graphics();
    layout.rows.forEach((row, y) =>
      [...row].forEach((symbol, x) => {
        if (symbol === "#") g.rect(x * S, y * S, S, S).fill(0x273142);
        else g.rect(x * S + 0.5, y * S + 0.5, S - 1, S - 1).fill(0x141b26);
      }),
    );
    this.floor.addChild(g);
    this.buildZones(layout.rows);
    const arrows = new Graphics();
    layout.rows.forEach((row, y) =>
      [...row].forEach((symbol, x) => {
        if ("^v<>".includes(symbol) && (x + y) % 2 === 0) this.arrow(arrows, x, y, symbol);
      }),
    );
    this.floor.addChild(arrows);
    const shelves = new Graphics();
    layout.shelves.forEach(({ cell: [x, y], category }) => {
      shelves.roundRect(x * S + 2, y * S + 1.5, S - 4, S - 3, 3).fill(num(CATEGORIES[category] ?? "#56657a"));
    });
    this.floor.addChild(shelves);
    this.buildCategoryNames(world);
    this.data = world;
    this.fit();
  }

  private arrow(g: Graphics, x: number, y: number, symbol: string): void {
    const angle = { "^": 0, ">": Math.PI / 2, v: Math.PI, "<": -Math.PI / 2 }[symbol]!;
    const turn = (dx: number, dy: number): [number, number] => [
      center(x) + dx * Math.cos(angle) - dy * Math.sin(angle),
      center(y) + dx * Math.sin(angle) + dy * Math.cos(angle),
    ];
    g.moveTo(...turn(-6, 3)).lineTo(...turn(0, -4)).lineTo(...turn(6, 3)).stroke({ width: 2, color: 0x3b4a60 });
  }

  private buildZones(rows: string[]): void {
    const g = new Graphics();
    this.floor.addChild(g);
    this.named = [];
    for (const zone of Object.values(ZONES)) {
      const cells: Cell[] = [];
      rows.forEach((row, y) => [...row].forEach((s, x) => zone.symbols.includes(s) && cells.push([x, y])));
      if (!cells.length) continue;
      for (const [x, y] of cells) {
        g.roundRect(x * S + 1, y * S + 1, S - 2, S - 2, 4).fill({ color: zone.color, alpha: 0.2 });
        g.roundRect(x * S + 1, y * S + 1, S - 2, S - 2, 4).stroke({ width: 1, color: zone.color, alpha: 0.65 });
        if (rows[y][x] === "C") this.bolt(g, x, y);
      }
      const xs = cells.map((c) => c[0]);
      const top = Math.min(...cells.map((c) => c[1]));
      const text = label(zone.label, 17, 0xc3cedd);
      const minX = Math.min(...xs) * S;
      const maxX = (Math.max(...xs) + 1) * S;
      // Contre un mur, le texte s'aligne sur le bord intérieur pour rester visible en entier.
      const alignRight = maxX > (rows[0].length - 3) * S && maxX - minX < 3 * S;
      const alignLeft = minX < 3 * S;
      text.anchor.set(alignRight ? 1 : alignLeft ? 0 : 0.5, 1);
      text.position.set(alignRight ? maxX : alignLeft ? minX : (minX + maxX) / 2, top * S - 4);
      if (zone.symbols === "K") text.position.set(minX + S * 1.5, top * S - 4);
      if (zone.symbols === "C") text.position.set((Math.min(...xs) + 1) * S, top * S - 4);
      this.place(text);
    }
  }

  private bolt(g: Graphics, x: number, y: number): void {
    const [cx, cy] = [center(x), center(y)];
    g.poly([cx + 3, cy - 10, cx - 6, cy + 2, cx - 1, cy + 2, cx - 3, cy + 10, cx + 6, cy - 2, cx + 1, cy - 2]).fill({ color: 0xfbd015, alpha: 0.55 });
  }

  private buildCategoryNames(world: World): void {
    const { shelves, categories } = world.info.layout;
    for (const [key, name] of Object.entries(categories)) {
      const cells = shelves.filter((s) => s.category === key).map((s) => s.cell);
      if (!cells.length) continue;
      const left = Math.min(...cells.map((c) => c[0]));
      const right = Math.max(...cells.map((c) => c[0])) + 1;
      const top = Math.min(...cells.map((c) => c[1]));
      const text = label(name, 17, 0xc3cedd);
      text.anchor.set(0.5, 1);
      text.position.set(((left + right) / 2) * S, top * S - 4);
      this.place(text);
    }
  }

  // --- Mise à jour à chaque image reçue ------------------------------------------------------------

  refresh(): void {
    const world = this.getWorld();
    if (!world || !this.ready) return;
    const key = `${world.info.scenario}|${world.info.layout.name}|${state.session?.version}`;
    if (key !== this.built) this.build(world);
    this.data = world;
    this.syncRobots(world);
    this.syncHumans(world);
    this.drawStock(world);
    this.drawHeat(world);
    this.drawReservations(world);
    this.drawObjects(world);
    this.drawTrucks(world);
  }

  private syncRobots(world: World): void {
    const seen = new Set<string>();
    for (const robot of world.fast.robots) {
      seen.add(robot.id);
      let token = this.robots.get(robot.id);
      if (!token) {
        token = new RobotToken(robot, robot.x, robot.y);
        token.root.on("pointertap", () => this.onRobot(robot.id));
        token.root.on("pointerover", () => (this.hovered = robot.id));
        token.root.on("pointerout", () => (this.hovered = null));
        this.robots.set(robot.id, token);
        this.fleet.addChild(token.root);
      }
      token.redraw(robot, state.selected === robot.id);
    }
    for (const [id, token] of this.robots) {
      if (seen.has(id)) continue;
      token.root.destroy({ children: true });
      this.robots.delete(id);
    }
  }

  private syncHumans(world: World): void {
    for (const human of world.fast.humans) {
      let token = this.humans.get(human.id);
      if (!token) {
        token = new HumanToken(human, human.x, human.y);
        token.root.on("pointerover", () => (this.hovered = human.id));
        token.root.on("pointerout", () => (this.hovered = null));
        this.humans.set(human.id, token);
        this.people.addChild(token.root);
      }
      token.redraw(human, world.info.halo);
    }
  }

  private drawStock(world: World): void {
    const g = this.fills.clear();
    world.info.layout.shelves.forEach(({ cell: [x, y] }, i) => {
      const fill = world.slow.fill[i];
      const height = S - 9;
      const low = fill < 0.15;
      g.rect(x * S + S - 9, y * S + 4.5, 4, height).fill({ color: 0x0b0f16, alpha: 0.65 });
      g.rect(x * S + S - 9, y * S + 4.5 + height * (1 - fill), 4, height * fill).fill(low ? 0xe5484d : 0xe8edf4);
    });
  }

  private drawHeat(world: World): void {
    const g = this.heat.clear();
    if (!state.display.heat) return;
    const max = Math.max(1, ...world.slow.heat.map((h) => h[2]));
    for (const [x, y, n] of world.slow.heat) g.rect(x * S, y * S, S, S).fill({ color: 0xf08030, alpha: 0.75 * Math.sqrt(n / max) });
  }

  private robotColor(id: string): number {
    const robot = this.robots.get(id)?.data;
    return num(STATES[robot?.state ?? "IDLE"].color);
  }

  private drawReservations(world: World): void {
    const g = this.reserved.clear();
    if (!state.display.reservations) return;
    // Plus la réservation est lointaine dans le temps, plus elle est transparente.
    const nearest = new Map<string, [number, number, number, string]>();
    for (const slot of world.fast.reserved) {
      const key = `${slot[0]},${slot[1]}`;
      const known = nearest.get(key);
      if (!known || slot[2] < known[2]) nearest.set(key, slot);
    }
    for (const [x, y, dt, robot] of nearest.values()) {
      g.rect(x * S + 2, y * S + 2, S - 4, S - 4).fill({ color: this.robotColor(robot), alpha: Math.max(0.05, 0.26 - dt * 0.014) });
    }
  }

  private drawObjects(world: World): void {
    const g = this.objects.clear();
    for (const { cell: [x, y], category } of world.fast.pallets) {
      g.roundRect(x * S + 6, y * S + 5, S - 12, S - 14, 2).fill(num(CATEGORIES[category] ?? "#8b98a9")).stroke({ width: 1.5, color: 0xe8edf4 });
      g.rect(x * S + 5, y * S + S - 8, S - 10, 3).fill(0xc99a5b);
    }
    for (const [x, y] of world.fast.spills) {
      g.ellipse(center(x), center(y), S * 0.45, S * 0.36).fill({ color: 0xe5484d, alpha: 0.85 });
      g.poly([center(x), center(y) - 9, center(x) + 9, center(y) + 7, center(x) - 9, center(y) + 7]).fill(0xfbd015);
    }
    for (const station of world.fast.packing) {
      // Petits colis empilés : travail en attente (gris) et colis prêts (bruns).
      const [x, y] = station.cell;
      for (let i = 0; i < Math.min(5, station.waiting); i++) g.rect(x * S + 2 + i * 6, (y + 1) * S + 3, 5, 5).fill(0x8b98a9);
      for (let i = 0; i < Math.min(5, station.output); i++) g.rect((x + 1) * S + 2 + i * 6, (y + 1) * S + 3, 5, 5).fill(0xc99a5b);
    }
    for (const station of world.fast.stations) {
      if (station.online) continue;
      for (const [x, y] of station.cells) {
        g.moveTo(x * S + 6, y * S + 6).lineTo(x * S + S - 6, y * S + S - 6).moveTo(x * S + S - 6, y * S + 6).lineTo(x * S + 6, y * S + S - 6).stroke({ width: 4, color: 0xe5484d });
      }
    }
  }

  private truckText(key: string, text: string, x: number, y: number, size = 14): void {
    let item = this.truckTexts.get(key);
    if (!item) {
      item = label(text, size);
      item.anchor.set(0.5);
      this.truckTexts.set(key, item);
      this.trucks.addChild(item);
    }
    if (item.text !== text) item.text = text;
    item.position.set(x, y);
    item.visible = true;
  }

  private drawTrucks(world: World): void {
    const g = (this.trucks.children[0] as Graphics | undefined) ?? this.trucks.addChild(new Graphics());
    g.clear();
    this.truckTexts.forEach((t) => (t.visible = false));
    const docks = (symbol: string): Cell[] => {
      const cells: Cell[] = [];
      world.info.layout.rows.forEach((row, y) => [...row].forEach((s, x) => s === symbol && cells.push([x, y])));
      return cells;
    };
    const body = (x: number, y: number, side: 1 | -1, color: number, alpha: number): void => {
      // Remorque contre le mur, cabine vers l'extérieur.
      const w = S * 3.4;
      const left = side < 0 ? x - w : x;
      g.roundRect(left, y - S * 0.72, w, S * 1.44, 5).fill({ color: 0x1d2736, alpha }).stroke({ width: 2, color, alpha });
      g.roundRect(side < 0 ? left - S * 0.8 : left + w + S * 0.08, y - S * 0.46, S * 0.72, S * 0.92, 5).fill({ color, alpha });
    };
    docks("R").forEach(([x, y], i) => {
      const truck = world.fast.trucks.in[i];
      if (!truck) return;
      const edge = x * S - S * 0.3;
      body(edge, center(y), -1, 0x9887ef, 1);
      this.truckText(`in${i}`, `${truck.name}\n${truck.left}/${truck.total} palettes`, edge - S * 1.7, center(y));
    });
    const last = Math.max(...docks("X").map(([x]) => x));
    docks("X").forEach(([x, y], i, all) => {
      const truck = world.fast.trucks.out[i];
      if (!truck) return;
      // Deux quais côte à côte : leurs camions sont dessinés l'un sous l'autre, contre le mur.
      const rank = all.slice(0, i).filter((c) => c[1] === y).length;
      [x, y] = [all.filter((c) => c[1] === y).length > 1 ? last : x, y + rank * 1.6];
      const edge = (x + 1) * S + S * 0.3;
      const urgent = truck.leaves_in <= 10;
      body(edge, center(y), 1, urgent ? 0xf08030 : 0x00a888, truck.present ? 1 : 0.25);
      const when = truck.present ? `départ ${truck.leaves_in} min` : "arrive bientôt";
      this.truckText(`out${i}`, `${truck.name} : ${truck.parcels} colis\n${when}`, edge + S * 1.7, center(y));
    });
  }

  // --- Animation à chaque rafraîchissement de l'écran ----------------------------------------------

  private animate(dt: number): void {
    const world = this.data;
    if (!world || !this.ready) return;
    const speed = Math.max(1, state.session?.speed ?? 1);
    const rate = 2 * speed; // cases par seconde à vide (2 pas par seconde à la vitesse ×1)
    const time = performance.now() / 1000;
    for (const token of [...this.robots.values(), ...this.humans.values()]) {
      const dx = token.tx - token.x;
      const dy = token.ty - token.y;
      const distance = Math.hypot(dx, dy);
      if (distance > 0.001) {
        // Robot chargé : une case tous les deux pas, donc un mouvement deux fois plus lent mais continu.
        const step = Math.max((token.loaded ? 0.55 : 1.05) * rate * dt, distance * Math.min(1, dt * rate * 0.6));
        const ratio = Math.min(1, step / distance);
        token.x += dx * ratio;
        token.y += dy * ratio;
      }
      token.root.position.set(center(token.x), center(token.y));
      // Plan réduit (écran partagé, grand entrepôt) : on grossit les agents pour qu'ils restent lisibles.
      token.root.scale.set(Math.min(1.7, Math.max(1, 0.66 / this.scale)));
    }
    for (const token of this.robots.values()) {
      const effect = STATES[token.data.state]?.effect;
      token.body.alpha = effect === "pulse" ? 0.72 + 0.28 * Math.sin(time * 4) : effect === "blink" ? (time % 0.6 < 0.3 ? 1 : 0.45) : 1;
      // Petit mouvement pendant les prises et les déposes.
      token.body.scale.set(token.data.working && token.data.state !== "CHARGING" ? 1 + 0.07 * Math.sin(time * 9) : 1);
    }
    if (state.follow && state.selected && this.robots.has(state.selected)) this.followRobot(this.robots.get(state.selected)!, dt);
    this.drawPaths(world);
    this.drawLinks(world);
    this.drawBubbles(world);
    this.dropUnused();
  }

  private followRobot(token: RobotToken, dt: number): void {
    const target = Math.max(this.scale, 1.5);
    this.setScale(this.scale + (target - this.scale) * Math.min(1, dt * 3));
    const x = this.app.screen.width / 2 - token.root.x * this.scale;
    const y = this.app.screen.height / 2 - token.root.y * this.scale;
    this.world.x += (x - this.world.x) * Math.min(1, dt * 5);
    this.world.y += (y - this.world.y) * Math.min(1, dt * 5);
    this.userView = true;
  }

  private drawPaths(world: World): void {
    const g = this.paths.clear();
    for (const robot of world.fast.robots) {
      const selected = robot.id === state.selected || robot.id === this.hovered;
      if ((!state.display.paths && !selected) || !robot.path.length) continue;
      const token = this.robots.get(robot.id);
      if (!token) continue;
      const color = num(STATES[robot.state]?.color ?? "#8b98a9");
      const points: [number, number][] = [[token.root.x, token.root.y], ...robot.path.map(([x, y]): [number, number] => [center(x), center(y)])];
      for (let i = 1; i < points.length; i++) this.dots(g, points[i - 1], points[i], color, selected ? 1 : 0.6, selected ? 2.8 : 2);
      const [ex, ey] = points[points.length - 1];
      g.circle(ex, ey, selected ? 6 : 4).stroke({ width: 2, color, alpha: selected ? 1 : 0.7 });
    }
  }

  private dots(g: Graphics, a: [number, number], b: [number, number], color: number, alpha: number, radius: number): void {
    const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const count = Math.max(1, Math.round(length / 10));
    for (let i = 1; i <= count; i++) {
      g.circle(a[0] + ((b[0] - a[0]) * i) / count, a[1] + ((b[1] - a[1]) * i) / count, radius).fill({ color, alpha });
    }
  }

  // --- Enchères, négociations et bulles --------------------------------------------------------------

  /** Renvoie l'élément déjà construit sous cette clé, ou le construit. */
  private reuse(layer: Container, base: string, make: () => Container): Container {
    let key = base;
    for (let i = 1; this.used.has(key); i++) key = `${base}#${i}`; // même texte affiché deux fois
    this.used.add(key);
    let item = this.cache.get(key);
    if (!item) {
      item = make();
      this.cache.set(key, item);
    }
    layer.addChild(item);
    return item;
  }

  private dropUnused(): void {
    for (const [key, item] of this.cache) {
      if (this.used.has(key)) continue;
      item.destroy({ children: true });
      this.cache.delete(key);
    }
    this.used.clear();
  }

  /** Pose un nom de zone. Sur un petit plan, un nom qui en recouvrirait un autre est omis. */
  private place(text: Text): void {
    const x0 = text.position.x - text.anchor.x * text.width;
    const box: Box = [x0, text.position.y - text.height, x0 + text.width, text.position.y];
    if (this.named.some(([a, b, c, d]) => box[0] < c && box[2] > a && box[1] < d && box[3] > b)) {
      text.destroy();
      return;
    }
    this.named.push(box);
    this.floor.addChild(text);
  }

  private tag(text: string, x: number, y: number, color: number, dark = false): void {
    // Étiquette à taille d'écran constante : lisible quel que soit le zoom.
    const inverse = 1 / Math.max(0.6, Math.min(1.6, this.scale));
    const item = this.reuse(this.linkTexts, `${text}|${color}|${dark}`, () => {
      const content = label(text, 11, dark ? 0x0b0f16 : INK, "700");
      content.anchor.set(0.5);
      const box = new Graphics()
        .roundRect(-content.width / 2 - 5, -content.height / 2 - 2, content.width + 10, content.height + 4, 5)
        .fill(dark ? color : 0x0b0f16)
        .stroke({ width: 1.5, color });
      const made = new Container();
      made.addChild(box, content);
      return made;
    });
    item.position.set(x, y);
    item.scale.set(inverse);
  }

  private drawLinks(world: World): void {
    const g = this.links.clear();
    this.linkTexts.removeChildren();
    if (state.display.auctions) {
      // Trois enchères au plus à l'écran : au-delà, on ne lit plus rien.
      const auctions = world.fast.auctions.slice(-3);
      for (const auction of auctions) {
        const tx = center(auction.cell[0]);
        const ty = center(auction.cell[1]);
        const open = auction.status === "ouverte";
        const wave = open ? ((performance.now() / 1000) % 1) * S * 1.6 : S * 0.5;
        g.circle(tx, ty, S * 0.4 + wave).stroke({ width: 2, color: num(ACTS.CFP.color), alpha: open ? 1 - wave / (S * 1.7) : 0.8 });
        Object.entries(auction.bids).slice(0, 5).forEach(([robot, cost]) => {
          const token = this.robots.get(robot);
          if (!token) return;
          const won = auction.winner === robot;
          const { x, y } = token.root;
          g.moveTo(x, y).lineTo(tx, ty).stroke({ width: won ? 3.5 : 1.2, color: won ? 0x22c06a : 0x9887ef, alpha: won ? 0.95 : 0.45 });
          this.tag(won ? `gagne à ${Math.round(cost)}` : `${Math.round(cost)}`, x + (tx - x) * 0.25, y + (ty - y) * 0.25, won ? 0x22c06a : 0x9887ef, won);
        });
        this.tag(open ? `Appel d'offres : ${auction.label}` : auction.label, tx, ty - S * 0.9, num(ACTS.CFP.color));
      }
    }
    const lastByPair = new Map(world.fast.negotiations.map((n) => [[n.a, n.b].sort().join(), n]));
    for (const { a, b, text } of lastByPair.values()) {
      const from = this.robots.get(a)?.root;
      const to = this.robots.get(b)?.root;
      if (!from || !to) continue;
      g.moveTo(from.x, from.y).lineTo(to.x, to.y).stroke({ width: 3, color: 0xffffff, alpha: 0.9 });
      this.tag(`${a} ${text}`, (from.x + to.x) / 2, (from.y + to.y) / 2 - S * 0.75, 0xffffff, true);
    }
  }

  private drawBubbles(world: World): void {
    this.bubbles.removeChildren();
    this.stems.clear();
    const all = state.narration || state.display.bubbles;
    const important = [this.hovered, state.selected];
    const speakers = world.fast.robots.filter((r) => important.includes(r.id) || (all && r.state !== "IDLE"));
    // Le robot survolé ou choisi d'abord, puis ceux dont l'activité est la plus parlante.
    const rank = (r: Robot): number => (important.includes(r.id) ? 0 : ["YIELDING", "BROKEN", "GOING_TO_CHARGE"].includes(r.state) ? 1 : 2);
    speakers.sort((a, b) => rank(a) - rank(b) || a.id.localeCompare(b.id));
    const placed: { x: number; y: number; w: number; h: number }[] = [];
    for (const robot of speakers.slice(0, MAX_BUBBLES)) {
      const token = this.robots.get(robot.id);
      if (token) this.bubble(`${robot.id} : ${robot.say}`, token.root.x, token.root.y, num(STATES[robot.state].color), placed, rank(robot) === 0);
    }
    const person = world.fast.humans.find((h) => h.id === this.hovered);
    const token = person && this.humans.get(person.id);
    if (person && token) this.bubble(`${person.id}, ${ROLES[person.role]?.label ?? person.role} : ${person.say}`, token.root.x, token.root.y, num(ROLES[person.role]?.color ?? "#ffd9a0"), placed, true);
  }

  private bubble(text: string, x: number, y: number, color: number, placed: { x: number; y: number; w: number; h: number }[], force: boolean): void {
    const inverse = 1 / Math.max(0.35, this.scale);
    const item = this.reuse(this.bubbles, `bulle|${text}|${color}`, () => {
      const style = new TextStyle({ fontFamily: FONT, fontSize: 12, fill: INK, fontWeight: "500", wordWrap: true, wordWrapWidth: 190 });
      const content = new Text({ text, style, resolution: 2 });
      const box = new Graphics().roundRect(0, 0, content.width + 16, content.height + 10, 7).fill({ color: 0x0f1520, alpha: 0.96 }).stroke({ width: 1.5, color });
      content.position.set(8, 5);
      const made = new Container();
      made.addChild(box, content);
      return made;
    });
    item.scale.set(inverse);
    const unit = 1 / this.scale; // pixels d'écran vers unités du plan
    const w = item.width;
    const h = item.height;
    // Quatre positions possibles autour du robot ; la première qui ne recouvre aucune autre bulle est retenue.
    const gap = S * 0.8;
    const options = [[x - w / 2, y - gap - h], [x - w / 2, y + gap], [x + gap, y - h / 2], [x - gap - w, y - h / 2]];
    const free = options.find(([bx, by]) => placed.every((p) => bx + w < p.x || p.x + p.w < bx || by + h < p.y || p.y + p.h < by));
    item.visible = Boolean(free) || force;
    if (!item.visible) return;
    let [bx, by] = free ?? options[0];
    // Une bulle ne sort jamais du cadre visible.
    const left = (4 - this.world.x) * unit;
    const top = (4 - this.world.y) * unit;
    bx = Math.max(left, Math.min(left + (this.app.screen.width - 8) * unit - w, bx));
    by = Math.max(top, Math.min(top + (this.app.screen.height - 8) * unit - h, by));
    placed.push({ x: bx, y: by, w, h });
    item.position.set(bx, by);
    const anchor = Math.max(bx, Math.min(bx + w, x));
    this.stems.moveTo(x, y).lineTo(anchor, Math.max(by, Math.min(by + h, y))).stroke({ width: 1.5 * inverse, color, alpha: 0.8 });
  }

  /** Remet la vue d'ensemble et cesse de suivre un robot. */
  reset(): void {
    if (state.follow) update({ follow: false });
    this.fit();
  }
}
