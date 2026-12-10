// One-minute presentation of HSG Connect. All numbers on screen come from
// src/data.json, exported from the real app (2,000 generated students, a
// fictional demo user "Alex Baumann", the real t-SNE map and top-10 feed).

// ======================================================================
// AI USAGE AND SOURCES (part of Simone)
// ----------------------------------------------------------------------
// Who: Simone, 7 December 2026. The whole video/ folder is new.
// AI used: Claude (Anthropic), in Claude Code (VS Code). Claude installed Node.js and Remotion,
//   exported the data from the app (src/data.json) and wrote all files in this folder.
// What I asked Claude (roughly): "Download Remotion and generate a one minute presentation of
//   the app."
// What I changed: Nothing by hand.
// Idea comes from: Claude. Colours and fonts are the ones of our app (Meli's design).
// Sources: Remotion (remotion.dev), Google Fonts Inter and Space Grotesk.
// What it does: Renders a 60-second video (out/hsg-connect.mp4) that presents the app: profile,
//   match score, suggestions, double opt-in and the Explore map.
// These notes were written with Claude's help on 10 December 2026 and checked by Simone.
// ======================================================================

import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadGrotesk } from "@remotion/google-fonts/SpaceGrotesk";
import React from "react";
import {
  AbsoluteFill, Easing, Sequence, interpolate, spring, useCurrentFrame, useVideoConfig,
} from "remotion";
import data from "./data.json";

const { fontFamily: inter } = loadInter("normal", { weights: ["400", "600", "700"] });
const { fontFamily: grotesk } = loadGrotesk("normal", { weights: ["600", "700"] });

export const FPS = 30;

// Scene lengths in seconds; they add up to 60.
const SCENES = [
  { id: "title", seconds: 6 },
  { id: "profile", seconds: 8 },
  { id: "score", seconds: 10 },
  { id: "feed", seconds: 9 },
  { id: "optin", seconds: 9 },
  { id: "map", seconds: 12 },
  { id: "outro", seconds: 6 },
] as const;
export const DURATION = SCENES.reduce((s, x) => s + x.seconds, 0) * FPS;

const GREEN = "#00692A";
const INK = "#15231B";
const MUTED = "#4A5A50";
const LINE = "#DDE3DE";
const BG = "#F4F7F4";
const GROUP_COLORS = ["#2F5D8A", "#C2410C", "#6B3E8C", "#00692A", "#9C2B4A", "#3D5A3F", "#B08900", "#1F5F6B", "#5A4A1E"];

const ME = { name: "Alex Baumann", short: "Alex B." };
const BEST = data.feed[0];

// ---------- helpers ----------

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.bezier(0.22, 1, 0.36, 1);

const fadeIn = (frame: number, start: number, length = 15) =>
  interpolate(frame, [start, start + length], [0, 1], { ...clamp, easing: ease });

const rise = (frame: number, start: number, distance = 30) => ({
  opacity: fadeIn(frame, start),
  transform: `translateY(${interpolate(fadeIn(frame, start), [0, 1], [distance, 0])}px)`,
});

const usePop = (delay: number) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config: { damping: 14, stiffness: 140 } });
};

/** Fades a whole scene in and out so cuts are soft. */
const Scene: React.FC<{ seconds: number; children: React.ReactNode; bg?: string }> = ({ seconds, children, bg = BG }) => {
  const frame = useCurrentFrame();
  const end = seconds * FPS;
  const opacity = Math.min(fadeIn(frame, 0, 12), interpolate(frame, [end - 12, end], [1, 0], clamp));
  return <AbsoluteFill style={{ background: bg, opacity, fontFamily: inter, color: INK }}>{children}</AbsoluteFill>;
};

const Kicker: React.FC<{ step: string; title: string; sub?: string }> = ({ step, title, sub }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ position: "absolute", left: 120, top: 90, ...rise(frame, 4) }}>
      <div style={{ fontSize: 24, fontWeight: 700, color: GREEN, letterSpacing: "0.08em", textTransform: "uppercase" }}>{step}</div>
      <div style={{ fontFamily: grotesk, fontSize: 64, fontWeight: 700, marginTop: 8 }}>{title}</div>
      {sub && <div style={{ fontSize: 28, color: MUTED, marginTop: 10, ...rise(frame, 14, 16) }}>{sub}</div>}
    </div>
  );
};

const Pill: React.FC<{ children: React.ReactNode; delay: number; green?: boolean }> = ({ children, delay, green }) => {
  const p = usePop(delay);
  return (
    <span style={{
      display: "inline-block", padding: "10px 20px", margin: "0 10px 10px 0", borderRadius: 999, fontSize: 24,
      background: green ? "#E3F0E7" : "#EEF1EE", color: green ? GREEN : INK, fontWeight: green ? 600 : 400,
      transform: `scale(${p})`, opacity: p,
    }}>{children}</span>
  );
};

const Avatar: React.FC<{ initials: string; color?: string; size?: number }> = ({ initials, color = GREEN, size = 72 }) => (
  <div style={{
    width: size, height: size, borderRadius: size, background: color, color: "white", display: "flex",
    alignItems: "center", justifyContent: "center", fontWeight: 700, fontSize: size * 0.36, flexShrink: 0,
  }}>{initials}</div>
);

const initials = (name: string) => name.split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase();

const ScoreRing: React.FC<{ value: number; size: number }> = ({ value, size }) => (
  <div style={{
    width: size, height: size, borderRadius: size, display: "flex", alignItems: "center", justifyContent: "center",
    background: `conic-gradient(${GREEN} ${value * 3.6}deg, #E3E8E4 0)`,
  }}>
    <div style={{
      width: size * 0.78, height: size * 0.78, borderRadius: size, background: "white", display: "flex",
      flexDirection: "column", alignItems: "center", justifyContent: "center",
    }}>
      <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: size * 0.26, color: GREEN }}>{Math.round(value)}%</div>
      <div style={{ fontSize: size * 0.08, color: MUTED, fontWeight: 600 }}>Match</div>
    </div>
  </div>
);

// ---------- 1. Title ----------

const Title = () => {
  const frame = useCurrentFrame();
  const logo = usePop(4);
  const sample = data.points.filter((_, i) => i % 5 === 0);
  const out = interpolate(frame, [6 * FPS - 12, 6 * FPS], [1, 0], clamp);
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 45%, #0B7A37, #004A1D)`, color: "white", fontFamily: inter, opacity: out }}>
      <svg width={1920} height={1080} style={{ position: "absolute", opacity: 0.22 }}>
        {sample.map(([x, y], i) => {
          const drift = Math.sin((frame + i * 7) / 40) * 6;
          return <circle key={i} cx={160 + x * 1600} cy={100 + (1 - y) * 880 + drift} r={3} fill="white" />;
        })}
      </svg>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column" }}>
        <div style={{
          fontFamily: grotesk, fontSize: 150, fontWeight: 700, letterSpacing: "-0.02em",
          transform: `scale(${0.85 + 0.15 * logo})`, opacity: logo,
        }}>HSG Connect</div>
        <div style={{ fontSize: 40, marginTop: 10, ...rise(frame, 30) }}>
          Find fellow HSG students to study, eat or do sport with.
        </div>
        <div style={{ fontSize: 26, marginTop: 60, opacity: 0.75 * fadeIn(frame, 70), letterSpacing: "0.06em" }}>
          SUGGESTIONS · DOUBLE OPT-IN · EXPLORE MAP
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------- 2. Profile ----------

const PROFILE_ROWS: [string, string[], boolean?][] = [
  ["Courses", ["Introduction to Programming"], true],
  ["Interests", ["Hiking", "Startups", "Bouldering"], true],
  ["Languages", ["German", "English"]],
  ["Free on", ["Tue · Lunch break", "Tue · Afternoon", "Thu · Lunch break", "Thu · Afternoon"]],
  ["Looking to", ["Study together", "Grab a coffee"], true],
  ["Working style", ["Works better in a group"]],
];

const Profile = () => {
  const frame = useCurrentFrame();
  return (
    <Scene seconds={8}>
      <Kicker step="Step 1 · Sign in with Google" title="Tell us who you are" sub="One short profile. Nothing else to set up." />
      <div style={{
        position: "absolute", left: 120, right: 120, top: 330, background: "white", borderRadius: 28,
        border: `1px solid ${LINE}`, padding: "40px 56px", display: "flex", gap: 60, ...rise(frame, 10, 50),
      }}>
        <div style={{ width: 340, display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
          <Avatar initials="AB" size={150} />
          <div style={{ fontFamily: grotesk, fontSize: 40, fontWeight: 700 }}>{ME.name}</div>
          <div style={{ fontSize: 24, color: MUTED, textAlign: "center" }}>22 · 3rd semester</div>
        </div>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 14 }}>
          {PROFILE_ROWS.map(([label, items, green], row) => (
            <div key={label} style={{ display: "flex", alignItems: "baseline", ...rise(frame, 22 + row * 16, 14) }}>
              <div style={{ width: 230, fontSize: 22, fontWeight: 600, color: MUTED }}>{label}</div>
              <div>{items.map((item, i) => <Pill key={item} delay={26 + row * 16 + i * 4} green={green}>{item}</Pill>)}</div>
            </div>
          ))}
        </div>
      </div>
    </Scene>
  );
};

// ---------- 3. Score ----------

const Score = () => {
  const frame = useCurrentFrame();
  const total = interpolate(frame, [40, 40 + BEST.breakdown.length * 18 + 20], [0, BEST.score], { ...clamp, easing: ease });
  return (
    <Scene seconds={10}>
      <Kicker step="Step 2 · The matching model" title="A score you can explain" sub="Five categories, 100 points. No shared language, no match." />
      <div style={{ position: "absolute", left: 120, top: 360, width: 1060, display: "flex", flexDirection: "column", gap: 34 }}>
        {BEST.breakdown.map((b, i) => {
          const start = 40 + i * 18;
          const fill = interpolate(frame, [start, start + 30], [0, b.points / b.max], { ...clamp, easing: ease });
          return (
            <div key={b.category} style={{ ...rise(frame, start - 10, 12) }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 28, marginBottom: 10 }}>
                <span style={{ fontWeight: 600 }}>{b.category}</span>
                <span style={{ color: MUTED }}><b style={{ color: INK }}>{Math.round(fill * b.max)}</b> / {b.max}</span>
              </div>
              <div style={{ height: 20, borderRadius: 999, background: "#E3E8E4", overflow: "hidden" }}>
                <div style={{ width: `${fill * 100}%`, height: "100%", background: GREEN, borderRadius: 999 }} />
              </div>
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", right: 140, top: 340, width: 520, display: "flex", flexDirection: "column", alignItems: "center", gap: 30 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 20, ...rise(frame, 20) }}>
          <Avatar initials="AB" size={64} />
          <span style={{ fontSize: 34, color: MUTED }}>×</span>
          <Avatar initials={initials(BEST.name)} color="#2F5D8A" size={64} />
          <span style={{ fontSize: 30, fontWeight: 600 }}>{BEST.name}</span>
        </div>
        <ScoreRing value={total} size={300} />
        <div style={{ display: "flex", flexDirection: "column", gap: 10, width: "100%" }}>
          {BEST.reasons.map((r, i) => (
            <div key={r} style={{ fontSize: 23, ...rise(frame, 170 + i * 14, 12) }}>
              <b style={{ color: GREEN }}>✓</b>&nbsp; {r}
            </div>
          ))}
        </div>
      </div>
    </Scene>
  );
};

// ---------- 4. Feed ----------

const Feed = () => {
  const frame = useCurrentFrame();
  const cards = data.feed.slice(0, 10);
  return (
    <Scene seconds={9}>
      <Kicker step="Step 3 · Your suggestions" title="Your 10 best matches, the moment you sign up"
        sub="Computed and stored on sign-up. Inactive, blocked and over-exposed students are left out." />
      <div style={{
        position: "absolute", left: 120, right: 120, top: 360, display: "grid",
        gridTemplateColumns: "repeat(5, 1fr)", gap: 24,
      }}>
        {cards.map((c, i) => {
          const p = spring({ frame: frame - 30 - i * 6, fps: FPS, config: { damping: 15 } });
          return (
            <div key={i} style={{
              background: "white", borderRadius: 20, border: `1px solid ${LINE}`, padding: 22, height: 270,
              display: "flex", flexDirection: "column", gap: 12, opacity: p,
              transform: `translateY(${(1 - p) * 60}px) scale(${0.9 + 0.1 * p})`,
            }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <Avatar initials={initials(c.name)} color={GROUP_COLORS[i % GROUP_COLORS.length]} size={56} />
                <span style={{ fontFamily: grotesk, fontSize: 34, fontWeight: 700, color: GREEN }}>{c.score}%</span>
              </div>
              <div style={{ fontSize: 26, fontWeight: 700 }}>{c.name}</div>
              <div style={{ fontSize: 17, color: MUTED, lineHeight: 1.3, height: 44, overflow: "hidden" }}>{c.programme}</div>
              <div style={{ fontSize: 17, lineHeight: 1.3 }}><b style={{ color: GREEN }}>✓</b> {c.reasons[0]}</div>
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 70, textAlign: "center", fontSize: 26, color: MUTED, opacity: fadeIn(frame, 120) }}>
        Each card has two buttons: <b style={{ color: GREEN }}>Contact this person</b> and <b style={{ color: INK }}>Not interested</b>
      </div>
    </Scene>
  );
};

// ---------- 5. Double opt-in ----------

const Person: React.FC<{ name: string; initials: string; color: string; button: string; pressed: boolean; x: number }> =
  ({ name, initials: ini, color, button, pressed, x }) => (
    <div style={{
      position: "absolute", left: x, top: 380, width: 460, background: "white", borderRadius: 24, border: `1px solid ${LINE}`,
      padding: 36, display: "flex", flexDirection: "column", alignItems: "center", gap: 20,
    }}>
      <Avatar initials={ini} color={color} size={110} />
      <div style={{ fontFamily: grotesk, fontSize: 38, fontWeight: 700 }}>{name}</div>
      <div style={{
        padding: "16px 30px", borderRadius: 14, fontSize: 24, fontWeight: 600, width: 340, textAlign: "center",
        background: pressed ? "#E3F0E7" : GREEN, color: pressed ? GREEN : "white",
        border: pressed ? `2px solid ${GREEN}` : "2px solid transparent",
      }}>{pressed ? `✓ ${button}` : button}</div>
    </div>
  );

const OptIn = () => {
  const frame = useCurrentFrame();
  const alexPressed = frame > 60;
  const otherPressed = frame > 130;
  const matched = spring({ frame: frame - 140, fps: FPS, config: { damping: 12 } });
  const states = [
    { label: "PENDING", at: 0 },
    { label: "ACCEPTED by Alex", at: 60 },
    { label: "ACCEPTED by both → MATCH", at: 130 },
  ];
  const current = states.filter((s) => frame >= s.at).length - 1;
  return (
    <Scene seconds={9}>
      <Kicker step="Step 4 · Double opt-in" title="Friends only when both say yes" sub="A request reveals nothing until the other side agrees." />
      <Person name={ME.short} initials="AB" color={GREEN} x={260} button={alexPressed ? "Request sent" : "Contact this person"} pressed={alexPressed} />
      <Person name={BEST.name} initials={initials(BEST.name)} color="#2F5D8A" x={1200}
        button={otherPressed ? "Accepted" : "Accept friend request"} pressed={otherPressed} />
      {/* request travelling from left to right */}
      {frame > 60 && frame < 140 && (
        <div style={{
          position: "absolute", top: 520, fontSize: 56,
          left: interpolate(frame, [62, 120], [760, 1120], { ...clamp, easing: ease }),
          opacity: interpolate(frame, [62, 70, 120, 135], [0, 1, 1, 0], clamp),
        }}>✉️</div>
      )}
      <div style={{
        position: "absolute", left: 760, top: 470, width: 400, textAlign: "center",
        transform: `scale(${matched})`, opacity: matched,
      }}>
        <div style={{ fontSize: 90 }}>🤝</div>
        <div style={{ fontFamily: grotesk, fontSize: 34, fontWeight: 700, color: GREEN }}>Now friends!</div>
        <div style={{ fontSize: 21, color: MUTED, marginTop: 6 }}>Emails are shared only now</div>
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 80, display: "flex", justifyContent: "center", gap: 18 }}>
        {states.map((s, i) => (
          <div key={s.label} style={{
            padding: "12px 24px", borderRadius: 999, fontSize: 22, fontWeight: 600,
            background: i === current ? GREEN : "#EEF1EE", color: i === current ? "white" : MUTED,
            opacity: i <= current ? 1 : 0.5,
          }}>{s.label}</div>
        ))}
      </div>
    </Scene>
  );
};

// ---------- 6. Explore map ----------

const MAP = { left: 110, top: 290, size: 740, width: 1050 };
const toScreen = (x: number, y: number) => [MAP.left + x * MAP.width, MAP.top + (1 - y) * MAP.size] as const;

const ExploreMap = () => {
  const frame = useCurrentFrame();
  const [mx, my] = toScreen(data.me[0], data.me[1]);
  const lassoR = 95;
  const lasso = interpolate(frame, [230, 270], [0, 1], { ...clamp, easing: ease });
  const star = spring({ frame: frame - 170, fps: FPS, config: { damping: 10 } });
  const nearby = data.points.filter(([x, y]) => {
    const [sx, sy] = toScreen(x, y);
    return Math.hypot(sx - mx, sy - my) < lassoR;
  }).length;
  return (
    <Scene seconds={12}>
      <Kicker step="Step 5 · Explore map" title="See the whole campus at once"
        sub="Every dot is a student. Distance = 1 − match score, so close means a good match." />
      <svg width={1920} height={1080} style={{ position: "absolute", left: 0, top: 0 }}>
        {data.points.map(([x, y, g], i) => {
          const [tx, ty] = toScreen(x, y);
          const t = interpolate(frame, [20 + (i % 60), 90 + (i % 60)], [0, 1], { ...clamp, easing: ease });
          const cx = MAP.left + MAP.width / 2 + (tx - MAP.left - MAP.width / 2) * t;
          const cy = MAP.top + MAP.size / 2 + (ty - MAP.top - MAP.size / 2) * t;
          const inLasso = lasso > 0.99 && Math.hypot(tx - mx, ty - my) < lassoR;
          return (
            <circle key={i} cx={cx} cy={cy} r={inLasso ? 5.5 : 4.2} fill={GROUP_COLORS[g % GROUP_COLORS.length]}
              opacity={(inLasso ? 1 : lasso > 0.99 ? 0.35 : 0.72) * t} />
          );
        })}
        {lasso > 0 && (
          <circle cx={mx} cy={my} r={lassoR * lasso} fill={`${GREEN}14`} stroke={GREEN} strokeWidth={3} strokeDasharray="10 8" />
        )}
        <g transform={`translate(${mx} ${my}) scale(${star})`} opacity={star}>
          <polygon points="0,-26 7,-8 26,-8 11,4 17,23 0,12 -17,23 -11,4 -26,-8 -7,-8"
            fill="#F5C400" stroke={INK} strokeWidth={2.5} />
          <text x={0} y={-36} textAnchor="middle" fontSize={30} fontWeight={700} fontFamily={inter} fill={INK}
            stroke="white" strokeWidth={6} paintOrder="stroke">You</text>
        </g>
      </svg>
      <div style={{ position: "absolute", left: 1240, top: 300, width: 580, display: "flex", flexDirection: "column", gap: 14 }}>
        <div style={{ fontSize: 22, fontWeight: 700, color: GREEN, letterSpacing: "0.06em", ...rise(frame, 90) }}>
          {data.groups.length} GROUPS FOUND BY SPECTRAL CLUSTERING
        </div>
        {data.groups.map((g, i) => (
          <div key={g.id} style={{
            display: "flex", gap: 14, alignItems: "center", background: "white", borderRadius: 16,
            border: `1px solid ${LINE}`, padding: "12px 18px", ...rise(frame, 100 + i * 10, 16),
          }}>
            <div style={{ width: 18, height: 18, borderRadius: 18, background: GROUP_COLORS[g.id % GROUP_COLORS.length], flexShrink: 0 }} />
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 20, fontWeight: 600, lineHeight: 1.25 }}>{g.name}</div>
              <div style={{ fontSize: 17, color: MUTED }}>{g.size} students · avg. match {Math.round(g.avg_score)}%</div>
            </div>
          </div>
        ))}
        <div style={{
          marginTop: 10, background: GREEN, color: "white", borderRadius: 16, padding: "16px 20px", fontSize: 22,
          ...rise(frame, 270, 16),
        }}>
          Lasso around you → <b>{nearby} people</b> to add as friends
        </div>
      </div>
    </Scene>
  );
};

// ---------- 7. Outro ----------

const Outro = () => {
  const frame = useCurrentFrame();
  const facts = [
    "Streamlit + Google login",
    "SQLite · SQLAlchemy",
    "Fan-out on write · double opt-in",
    "scikit-learn: spectral clustering + t-SNE",
    "38 automated tests",
  ];
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 45%, #0B7A37, #004A1D)`, color: "white", fontFamily: inter }}>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 20 }}>
        <div style={{ fontFamily: grotesk, fontSize: 120, fontWeight: 700, ...rise(frame, 0) }}>Find your people.</div>
        <div style={{ fontSize: 40, ...rise(frame, 12) }}>HSG Connect</div>
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 14, marginTop: 50, width: 1500 }}>
          {facts.map((f, i) => (
            <div key={f} style={{
              padding: "12px 24px", borderRadius: 999, border: "2px solid rgba(255,255,255,0.5)", fontSize: 24,
              ...rise(frame, 30 + i * 8, 14),
            }}>{f}</div>
          ))}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------- timeline ----------

const COMPONENTS: Record<(typeof SCENES)[number]["id"], React.FC> = {
  title: Title, profile: Profile, score: Score, feed: Feed, optin: OptIn, map: ExploreMap, outro: Outro,
};

export const HSGConnect = () => {
  let from = 0;
  return (
    <AbsoluteFill style={{ background: BG }}>
      {SCENES.map(({ id, seconds }) => {
        const Component = COMPONENTS[id];
        const start = from;
        from += seconds * FPS;
        return (
          <Sequence key={id} from={start} durationInFrames={seconds * FPS} name={id}>
            <Component />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
