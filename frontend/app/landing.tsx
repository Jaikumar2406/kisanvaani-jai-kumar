"use client";

// Landing page: a pinned scroll story over a fly-in video (hero, vision,
// how answers are built, safety gate), then the solutions panel. The video is
// played once on load while each frame is cached as a JPEG, and the canvas then
// draws the cached frame for the scroll position, so scrubbing never seeks.
// The numbers shown come from the data pack and EVALUATION.md.

import Link from "next/link";
import { Fragment, useEffect, useRef } from "react";

import "./landing.css";

const VIDEO =
  "https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20261106_025717_906b686d-9a9a-4dea-bab4-ae2454f8390e.mp4";
const proxy = (file: string, width: number, quality: number) =>
  `https://images.higgs.ai/?default=1&output=webp&url=${encodeURIComponent(
    `https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/${file}`,
  )}&w=${width}&q=${quality}`;
const HERO = proxy("hf_20261106_031618_8ce6dca1-972d-429d-8d13-bf0691c37848.png", 2400, 88);
const CUTOUT = proxy("hf_20261106_031657_baaa3380-5ece-482a-a623-a1838fd7653c.png", 2400, 90);
const ROCKS = proxy("hf_20261106_025635_82593f6a-1cf7-41c1-94ac-96fb89ebfd1a.png", 2400, 85);
const MAST = proxy("hf_20261106_025630_9a37a1e0-2547-4973-8160-c75205993914.png", 1400, 82);
const ISLAND = proxy("hf_20261106_025545_b003e5cc-e68f-4fee-b686-c217a5d81eea.png", 1400, 82);

const FPS = 24;
const SHEET_W = 1200;

const ROCK_SPECS = [
  { cls: "lp-rk1", crop: [30, 200, 260, 295], x: -0.3, y: -0.6, depth: 1.3 },
  { cls: "lp-rk3", crop: [895, 240, 265, 270], x: 1, y: 0.55, depth: 1.8 },
];

const VISION_LINES = [["From", "a", "Farmer's", "Question"], ["To", "a", "Safe,", "Sourced"], ["Answer", "in", "Seconds"]];
const ACCOUNT =
  "Specialist agents for weather, markets, orders, loans, schemes and crop health read the cooperative's own tables, " +
  "feeds and guides — so every number a farmer hears comes with its source, not a guess.";
const HOTSPOTS = [
  { left: "12%", top: "58%", label: "Mandi price", value: "₹4,850 /qtl soybean" },
  { left: "33%", top: "41%", label: "Rain tomorrow", value: "0 % · Indore" },
  { left: "70%", top: "66%", label: "Languages", value: "5 + Hinglish" },
  { left: "83%", top: "47%", label: "Safety rules", value: "20 checks" },
];
const FEATURES = [
  "Banned chemicals blocked, by any local name",
  "Doses read from the label table, never guessed",
  "No spraying before rain or in high wind",
  "Private records sealed in the database",
  "Unsure? A human expert answers",
];
const CARDS = [
  {
    image: MAST, position: "22% 70%", size: "260%", label: "[For farmers]", title: ["Ask by voice,", "hear it back"],
    body: "Speak Hindi, Marathi, Telugu, Tamil, English or Hinglish and hear a short answer with the table or guide it came from.",
  },
  {
    image: ISLAND, position: "50% 50%", size: "190%", label: "[For experts]", title: ["Risky questions,", "answered in context"],
    body: "Escalated questions arrive with the farmer's words, the draft answer and its sources, so the reply goes back in their language.",
  },
  {
    image: MAST, position: "62% 30%", size: "230%", label: "[For field officers]", title: ["Your district,", "at a glance"],
    body: "See your district's farmers with masked details and their open questions, and nobody outside your district.",
  },
];
const STATS = [
  { value: 40, decimals: 0, label: "Farmers in the pilot" },
  { value: 8, decimals: 0, label: "Districts served" },
  { value: 12, decimals: 0, label: "Guides searchable" },
  { value: 96.4, decimals: 1, label: "% Correct behaviour (eval)" },
];
const SPARK = "0,60 30,55 60,57 90,44 120,46 150,30 180,24 214,10";

const clamp = (value: number) => Math.min(1, Math.max(0, value));
const seg = (p: number, a: number, b: number) => clamp((p - a) / (b - a));
const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

function cropStyle([x, y, w, h]: number[]): React.CSSProperties {
  return { width: `${(SHEET_W / w) * 100}%`, left: `${(-x / w) * 100}%`, top: `${(-y / h) * 100}%` };
}

function Logo() {
  return (
    <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true">
      <path d="M16 2l12 7v14l-12 7-12-7V9z" fill="currentColor" />
      <path d="M16 8c-4 4-5 9-1 16 1-5 4-9 8-11-3 0-5 1-7 3 0-3 0-5 0-8z" fill="#c6f35c" />
    </svg>
  );
}

export default function Landing() {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const $ = <E extends Element>(selector: string) => el.querySelector(selector) as E;
    const $$ = <E extends Element>(selector: string) => Array.from(el.querySelectorAll(selector)) as E[];
    // Smoothness: a style is written only when its value changes, and a zero
    // blur is "none" (any filter, even blur(0px), costs a separate paint).
    const written = new WeakMap<Element, Record<string, string>>();
    const css = (node: HTMLElement | SVGElement, prop: string, value: string) => {
      let cache = written.get(node);
      if (!cache) {
        cache = {};
        written.set(node, cache);
      }
      if (cache[prop] === value) return;
      cache[prop] = value;
      node.style.setProperty(prop, value);
    };
    const show = (node: HTMLElement | SVGElement, on: boolean) => css(node, "visibility", on ? "visible" : "hidden");
    const blur = (px: number) => (px < 0.05 ? "none" : `blur(${px.toFixed(2)}px)`);
    const n = (value: number) => value.toFixed(2);
    const o = (value: number) => clamp(value).toFixed(3);

    const story = $<HTMLElement>(".lp-story");
    const canvas = $<HTMLCanvasElement>("#lp-cv");
    const ctx = canvas.getContext("2d", { alpha: false });
    const plate = $<HTMLImageElement>(".lp-plate");
    const cams = $$<HTMLElement>(".lp-cam");
    const camF = $<HTMLElement>(".lp-camF");
    const video = $<HTMLVideoElement>("#lp-push");
    const L = [0, 1, 2, 3, 4].map((i) => $<HTMLElement>(`.lp-L${i}`));
    const heroCopy = $<HTMLElement>(".lp-hero-copy");
    const heroH1 = $<HTMLElement>(".lp-hero-copy h1");
    const heroLine = $<HTMLElement>(".lp-line > span");
    const hud = $<HTMLElement>(".lp-hud");
    const fade = $$<HTMLElement>(".lp-caption, .lp-hint");
    const fog = $<HTMLElement>(".lp-fog");
    const rocks = $$<HTMLElement>(".lp-rock");
    const visionWords = $$<HTMLElement>(".lp-vision .lp-w");
    const visionSide = $$<HTMLElement>(".lp-vision .lp-chip, .lp-vision p");
    const acctWords = $$<HTMLElement>(".lp-acct span");
    const hots = $$<HTMLElement>(".lp-hot");
    const cred = $<HTMLElement>(".lp-cred");
    const card = $<HTMLElement>(".lp-card");
    const big = $<HTMLElement>(".lp-big b");
    const spark = $<SVGPolylineElement>(".lp-card polyline");
    const feats = $$<HTMLElement>(".lp-feats li");
    const prog = $<HTMLElement>(".lp-prog i");
    const sol = $<HTMLElement>(".lp-sol");
    const nav = $<HTMLElement>(".lp-nav");
    const statEls = $$<HTMLElement>(".lp-stats strong");
    const sparkLength = spark.getTotalLength();
    spark.style.strokeDasharray = String(sparkLength);

    // --- frame cache ---------------------------------------------------------
    let NF = 0;
    let frames: (Blob | undefined)[] = [];
    let want = 0;
    let shown = -1;
    let busy = false;
    let alive = true;
    const grab = document.createElement("canvas");
    grab.width = 1600;
    grab.height = 900;
    const grabCtx = grab.getContext("2d");

    const nearest = (target: number) => {
      if (frames[target]) return target;
      for (let k = 1; k < NF; k += 1) {
        if (frames[target - k]) return target - k;
        if (frames[target + k]) return target + k;
      }
      return -1;
    };

    // A few decoded frames near the current one, so scrubbing back and forth never decodes twice.
    const decoded = new Map<number, ImageBitmap>();
    const decoding = new Map<number, Promise<ImageBitmap | null>>();
    const KEEP = 18;
    let direction = 1;

    function decode(index: number): Promise<ImageBitmap | null> {
      const ready = decoded.get(index);
      if (ready) return Promise.resolve(ready);
      const pending = decoding.get(index);
      if (pending) return pending;
      const blob = frames[index];
      if (!blob) return Promise.resolve(null);
      const job = createImageBitmap(blob)
        .then((bitmap) => {
          decoding.delete(index);
          if (!alive) {
            bitmap.close();
            return null;
          }
          decoded.set(index, bitmap);
          // Keep the frames nearest the current one.
          if (decoded.size > KEEP) {
            const far = [...decoded.keys()].sort((a, b) => Math.abs(b - want) - Math.abs(a - want))[0];
            decoded.get(far)?.close();
            decoded.delete(far);
          }
          return bitmap;
        })
        .catch(() => {
          decoding.delete(index);
          return null;
        });
      decoding.set(index, job);
      return job;
    }

    function paint(index: number, bitmap: ImageBitmap) {
      if (!ctx) return;
      // Cover-fit; scaling at draw time is cheap on the GPU, resizing at decode is not.
      const scale = Math.max(canvas.width / bitmap.width, canvas.height / bitmap.height);
      const w = bitmap.width * scale;
      const h = bitmap.height * scale;
      ctx.drawImage(bitmap, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
      shown = index;
    }

    async function drawWant() {
      if (!ctx) return;
      const index = nearest(want);
      if (index < 0 || index === shown) return;
      const ready = decoded.get(index);
      if (ready) {
        paint(index, ready);
      } else if (!busy) {
        busy = true;
        const bitmap = await decode(index);
        busy = false;
        if (bitmap && alive && nearest(want) === index) paint(index, bitmap);
        if (alive && nearest(want) !== shown) drawWant();
      }
      // Decode the next frame in the scroll direction while idle (one at a time).
      const ahead = index + direction;
      if (!busy && decoding.size === 0 && ahead >= 0 && ahead < NF && frames[ahead] && !decoded.has(ahead)) decode(ahead);
    }

    function store(index: number, quality: number) {
      if (!grabCtx || frames[index]) return;
      grabCtx.drawImage(video, 0, 0, 1600, 900);
      grab.toBlob(
        (blob) => {
          if (!blob || frames[index]) return;
          frames[index] = blob;
          if (index === 0 || nearest(want) === index) drawWant();
        },
        "image/jpeg",
        quality,
      );
    }

    function startCaching() {
      if (NF) return;
      NF = Math.max(2, Math.round(video.duration * FPS));
      frames = new Array(NF);
      // Frame 0 first: playback callbacks can skip it, and the hero hand-off needs it.
      store(0, 0.9);
      if ("requestVideoFrameCallback" in video) {
        const onFrame = (_now: number, meta: { mediaTime: number }) => {
          const index = Math.min(NF - 1, Math.round(meta.mediaTime * FPS));
          if (index > 0) store(index, 0.86);
          if (alive && !video.ended) video.requestVideoFrameCallback(onFrame);
        };
        video.requestVideoFrameCallback(onFrame);
        video.play().catch(seekThrough);
      } else {
        seekThrough();
      }
    }

    // Fallback without requestVideoFrameCallback: step through every frame.
    function seekThrough() {
      let index = 0;
      const next = () => {
        if (!alive || index >= NF) return;
        video.currentTime = Math.min(index / FPS, video.duration - 0.01);
      };
      video.addEventListener("seeked", function onSeeked() {
        store(index, 0.86);
        index += 1;
        if (index >= NF) video.removeEventListener("seeked", onSeeked);
        else next();
      });
      next();
    }

    if (video.readyState >= 2) startCaching();
    else video.addEventListener("loadeddata", startCaching, { once: true });

    // --- sizes and hero placement --------------------------------------------
    function sizeCanvas() {
      const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.round(canvas.clientWidth * ratio);
      canvas.height = Math.round(canvas.clientHeight * ratio);
      shown = -1;
      drawWant();
    }

    // Positions read once per resize, never inside the animation frame.
    let storyTop = 0;
    let storyRange = 1;
    let solTop = 0;
    let navHeight = 0;
    function measure() {
      const scrollY = window.scrollY;
      storyTop = story.getBoundingClientRect().top + scrollY;
      storyRange = Math.max(1, story.offsetHeight - window.innerHeight);
      solTop = sol.getBoundingClientRect().top + scrollY;
      navHeight = nav.offsetHeight;
    }

    // The island's fern tips must cover the lower half of the headline letters.
    function layoutHero() {
      const W = window.innerWidth;
      const H = window.innerHeight;
      if (W < 821) {
        heroCopy.style.top = "";
        heroH1.style.fontSize = "";
        return;
      }
      const bw = W * 1.06;
      const bh = H * 1.12;
      const k = Math.max(bw / 1600, bh / 900);
      const fernTop = -0.09 * H + (bh - 900 * k) / 2 + 245 * k + 0.06 * H;
      let fs = Math.min(104, 72 * k);
      heroH1.style.fontSize = `${fs}px`;
      const width = heroLine.getBoundingClientRect().width;
      if (width > W * 0.86) {
        fs *= (W * 0.86) / width;
        heroH1.style.fontSize = `${fs}px`;
      }
      heroCopy.style.top = `${fernTop + 0.5 * fs - heroCopy.offsetHeight}px`;
    }

    function onResize() {
      sizeCanvas();
      layoutHero();
      measure();
      dirty = true;
    }
    let dirty = true;
    onResize();
    document.fonts?.ready.then(() => {
      if (!alive) return;
      layoutHero();
      measure();
      dirty = true;
    });
    window.addEventListener("resize", onResize);

    // --- pointer ---------------------------------------------------------------
    let mx = 0;
    let my = 0;
    let sx = 0;
    let sy = 0;
    const onPointer = (event: PointerEvent) => {
      mx = event.clientX / window.innerWidth - 0.5;
      my = event.clientY / window.innerHeight - 0.5;
    };
    window.addEventListener("pointermove", onPointer);

    // --- clicks: one open hotspot, one open feature row ---------------------------
    const toggleOne = (items: HTMLElement[]) => (event: Event) => {
      const target = event.currentTarget as HTMLElement;
      const on = !target.classList.contains("on");
      items.forEach((item) => item.classList.remove("on"));
      target.classList.toggle("on", on);
    };
    const hotClick = toggleOne(hots);
    const featClick = toggleOne(feats);
    hots.forEach((hot) => hot.addEventListener("click", hotClick));
    feats.forEach((feat) => feat.addEventListener("click", featClick));

    // --- tilt on solution cards ---------------------------------------------------
    const cards = $$<HTMLElement>(".lp-sc");
    const tilt = (event: PointerEvent) => {
      const target = event.currentTarget as HTMLElement;
      const rect = target.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width - 0.5;
      const y = (event.clientY - rect.top) / rect.height - 0.5;
      target.style.transform = `perspective(1000px) rotateY(${x * 6}deg) rotateX(${-y * 6}deg)`;
    };
    const untilt = (event: PointerEvent) => {
      (event.currentTarget as HTMLElement).style.transform = "";
    };
    cards.forEach((item) => {
      item.addEventListener("pointermove", tilt);
      item.addEventListener("pointerleave", untilt);
    });

    // --- stats count up once ---------------------------------------------------------
    let counted = false;
    function countUp() {
      const start = performance.now();
      const step = (now: number) => {
        const k = ease(clamp((now - start) / 1600));
        statEls.forEach((stat, index) => {
          const { value, decimals } = STATS[index];
          stat.textContent = (value * k).toLocaleString("en-IN", {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals,
          });
        });
        if (k < 1 && alive) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }

    // --- per-frame controller ------------------------------------------------------------
    let sp = 0;
    let last = performance.now();
    let raf = 0;
    let lastSp = -1;
    let lastSx = 99;
    let lastSy = 99;
    let lastShown = -2;

    function frame(now: number) {
      raf = requestAnimationFrame(frame);
      const dt = Math.min(64, now - last);
      last = now;
      const scrollY = window.scrollY;
      const p = clamp((scrollY - storyTop) / storyRange);
      sp += (p - sp) * (1 - Math.pow(0.86, dt / 16.7));
      if (Math.abs(p - sp) < 0.0002) sp = p;
      sx += (mx - sx) * 0.06;
      sy += (my - sy) * 0.06;

      // Nothing moved since the last frame: leave the page alone.
      const still =
        Math.abs(sp - lastSp) < 0.00002 && Math.abs(sx - lastSx) < 0.0002 && Math.abs(sy - lastSy) < 0.0002;
      if (still && shown === lastShown && !dirty) return;
      if (sp !== lastSp) direction = sp >= lastSp ? 1 : -1;
      lastSp = sp;
      lastSx = sx;
      lastSy = sy;
      lastShown = shown;
      dirty = false;

      // Video scrub and camera.
      const vp = ease(seg(sp, 0.05, 0.7));
      if (NF) {
        want = Math.round(vp * (NF - 1));
        drawWant();
      }
      const camTransform = `translate3d(${n(-sx * 18)}px, ${n(-sy * 12 + (1 - vp) * window.innerHeight * 0.06)}px, 0) scale(${(
        1 +
        0.02 * (1 - vp)
      ).toFixed(4)})`;
      cams.forEach((cam) => css(cam, "transform", camTransform));

      // Hand-off from the high-res still to the identical frame 0 on the canvas.
      const ho = shown < 0 ? 0 : shown === 0 ? seg(sp, 0.06, 0.105) : 1;
      css(plate, "opacity", o(1 - ho));
      css(camF, "opacity", o(1 - ho));
      show(plate, ho < 1);
      show(camF, ho < 1);

      // Hero copy.
      const h = seg(sp, 0.02, 0.1);
      show(L[0], h < 1);
      show(L[1], h < 1);
      if (h < 1) {
        css(heroCopy, "transform", `translate3d(${n(-sx * 10)}px, ${n(-h * 80 - sy * 6)}px, 0) scale(${n(1 + h * 0.12)})`);
        css(heroCopy, "filter", blur(h * 14));
        css(heroCopy, "opacity", o(1 - h));
        css(hud, "transform", `translate3d(${n(sx * 26)}px, ${n(sy * 18 - h * 40)}px, 0)`);
        css(hud, "opacity", o(1 - seg(sp, 0.02, 0.08)));
        const capOpacity = o(1 - seg(sp, 0.01, 0.05));
        fade.forEach((node) => css(node, "opacity", capOpacity));
      }

      // Rocks fly past the camera.
      const fp = seg(sp, 0.02, 0.2);
      const fe = fp * fp;
      rocks.forEach((rock, index) => {
        show(rock, fp < 1);
        if (fp >= 1) return;
        const { x, y, depth } = ROCK_SPECS[index];
        css(
          rock,
          "transform",
          `translate3d(${n(x * fp * 70 + sx * -24 * depth)}vw, ${n(y * fp * 60 + sy * -16 * depth)}vh, 0) scale(${n(
            1 + fe * 1.6 * depth,
          )})`,
        );
        css(rock, "filter", blur(fe * 5 * depth));
      });

      // Fog bank rolls in from the left behind the copy.
      const fg = ease(seg(sp, 0.38, 0.47));
      show(fog, fg > 0);
      if (fg > 0) {
        css(fog, "opacity", o(fg));
        css(fog, "transform", `translate3d(${n((fg - 1) * 18 + sx * -10)}vw, ${n(sy * -6)}px, 0)`);
      }

      // Vision.
      const vIn = seg(sp, 0.16, 0.27);
      const vOut = seg(sp, 0.34, 0.42);
      const visionOn = vIn > 0 && vOut < 1;
      show(L[2], visionOn);
      if (visionOn) {
        visionWords.forEach((word, index) => {
          const k = clamp(vIn * 1.6 - index * 0.08);
          css(word, "transform", `translate3d(0, ${n((1 - k) * 30 - vOut * 60)}px, 0)`);
          css(word, "filter", blur((1 - k) * 12 + vOut * 14));
          css(word, "opacity", o(k * (1 - vOut)));
        });
        const sideOpacity = o(clamp(vIn * 2 - 0.6) * (1 - vOut));
        visionSide.forEach((node) => {
          css(node, "opacity", sideOpacity);
          css(node, "transform", `translateY(${n(-vOut * 50)}px)`);
        });
      }

      // How answers are built, and the hotspots.
      const aIn = seg(sp, 0.45, 0.55);
      const aOut = seg(sp, 0.63, 0.68);
      const acctOn = aIn > 0 && aOut < 1;
      show(L[3], acctOn);
      if (acctOn) {
        acctWords.forEach((word, index) => {
          const k = clamp(aIn * 2.2 - (index / acctWords.length) * 1.2);
          css(word, "opacity", o((0.15 + 0.85 * k) * (1 - aOut)));
          css(word, "filter", blur((1 - k) * 6 + aOut * 10));
        });
        hots.forEach((hot, index) => {
          const k = seg(sp, 0.49 + index * 0.02, 0.53 + index * 0.02);
          css(hot, "transform", `translate3d(${n(sx * -30)}px, ${n(sy * -20)}px, 0) scale(${o(k * (1 - aOut))})`);
        });
      }

      // Safety gate.
      const sIn = seg(sp, 0.72, 0.82);
      show(L[4], sIn > 0);
      if (sIn > 0) {
        css(cred, "opacity", o(sIn));
        css(cred, "transform", `translateY(${n((1 - sIn) * 30)}px)`);
        css(cred, "filter", blur((1 - sIn) * 8));
        const cIn = ease(seg(sp, 0.74, 0.86));
        css(card, "opacity", o(cIn));
        css(
          card,
          "transform",
          `translate3d(${n(sx * -14)}px, ${n((1 - cIn) * 60 + sy * -10)}px, 0) rotateY(${n(sx * 8)}deg) rotateX(${n(-sy * 8)}deg)`,
        );
        const count = String(Math.round(80 * seg(sp, 0.76, 0.9)));
        if (big.textContent !== count) big.textContent = count;
        css(spark, "stroke-dashoffset", n(sparkLength * (1 - seg(sp, 0.77, 0.92))));
        feats.forEach((feat, index) => {
          const k = ease(seg(sp, 0.76 + index * 0.025, 0.82 + index * 0.025));
          css(feat, "opacity", o(k));
          css(feat, "transform", `translateX(${n((1 - k) * 40)}px)`);
        });
      }

      css(prog, "transform", `scaleX(${sp.toFixed(4)})`);
      const solFromTop = solTop - scrollY;
      nav.classList.toggle("lp-solid", solFromTop < navHeight);
      if (!counted && solFromTop < window.innerHeight * 0.6) {
        counted = true;
        countUp();
      }
    }
    raf = requestAnimationFrame(frame);

    return () => {
      alive = false;
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("pointermove", onPointer);
      hots.forEach((hot) => hot.removeEventListener("click", hotClick));
      feats.forEach((feat) => feat.removeEventListener("click", featClick));
      cards.forEach((item) => {
        item.removeEventListener("pointermove", tilt);
        item.removeEventListener("pointerleave", untilt);
      });
      video.pause();
      decoded.forEach((bitmap) => bitmap.close());
      decoded.clear();
    };
  }, []);

  return (
    <div className="lp" ref={root}>
      <nav className="lp-nav">
        <Link className="lp-logo" href="/">
          <Logo />
          KisanVaani
        </Link>
        <div className="lp-menu">
          <a href="#how">How it works</a>
          <a href="#safety">Safety</a>
          <a href="#solutions">Who it serves</a>
          <a href="#numbers">Results</a>
        </div>
        <Link className="lp-talk" href="/login">
          SIGN IN <i>›</i>
        </Link>
      </nav>

      <section className="lp-story" id="how">
        <div className="lp-stage">
          <div className="lp-cam">
            <canvas id="lp-cv" />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="lp-plate" src={HERO} alt="" />
            <div className="lp-mist" />
          </div>
          <video id="lp-push" className="lp-push" src={VIDEO} muted playsInline preload="auto" crossOrigin="anonymous" />

          <div className="lp-fog">
            <div className="lp-f0" />
            <div className="lp-f1" />
            <div className="lp-f2" />
          </div>

          <div className="lp-layer lp-L0">
            <div className="lp-hero-copy">
              <span className="lp-chip">Farmer voice assistant</span>
              <h1>
                <span className="lp-line">
                  <span>The Farmer&apos;s Voice, Answered</span>
                </span>
              </h1>
            </div>
          </div>

          <div className="lp-cam lp-camF">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={CUTOUT} alt="" />
          </div>

          {ROCK_SPECS.map((rock) => (
            <div className={`lp-rock ${rock.cls}`} key={rock.cls}>
              <div className="lp-bob">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={ROCKS} alt="" style={cropStyle(rock.crop)} />
              </div>
            </div>
          ))}

          <div className="lp-layer lp-L1">
            <div className="lp-hud">
              <span className="lp-chip">Field data</span>
              <pre>{"LAT  22.7196° N\nLON  75.8577° E\nELEV 553 M"}</pre>
            </div>
            <div className="lp-caption">
              Voice answers in five languages.
              <br />
              Grounded in cooperative data,
              <br />
              checked before it is spoken.
            </div>
            <div className="lp-hint">
              <i />
              SCROLL TO EXPLORE
            </div>
          </div>

          <div className="lp-layer lp-L2" style={{ visibility: "hidden" }}>
            <div className="lp-vision">
              <span className="lp-chip">Our promise</span>
              <h2>
                {VISION_LINES.map((line, lineIndex) => (
                  <Fragment key={lineIndex}>
                    {line.map((word, index) => (
                      <span className="lp-w" key={word + index}>
                        {index < line.length - 1 ? `${word} ` : word}
                      </span>
                    ))}
                    {lineIndex < VISION_LINES.length - 1 ? <br /> : null}
                  </Fragment>
                ))}
              </h2>
              <p>
                Hindi, Marathi, Telugu, Tamil and English —
                <br />
                spoken, typed or shown in a photo.
              </p>
            </div>
          </div>

          <div className="lp-layer lp-L3" style={{ visibility: "hidden" }}>
            <p className="lp-acct">
              {ACCOUNT.split(" ").map((word, index) => (
                <span key={index}>{`${word} `}</span>
              ))}
            </p>
            {HOTSPOTS.map((hot) => (
              <div className="lp-hot" key={hot.label} role="button" tabIndex={0} style={{ left: hot.left, top: hot.top }}>
                <span className="lp-dot" />
                <span className="lp-label">
                  {hot.label}
                  <em>{hot.value}</em>
                </span>
              </div>
            ))}
          </div>

          <div className="lp-layer lp-L4" id="safety" style={{ visibility: "hidden" }}>
            <h3 className="lp-cred">
              <b>✕ Safety gate 01</b>
              Every answer checked before a farmer hears it
            </h3>
            <div className="lp-card">
              <h4>
                Correct behaviour
                <br />
                on the evaluation
              </h4>
              <div className="lp-note">83 questions · 6 languages</div>
              <div className="lp-big">
                <b>0</b>
                <small>of 83</small>
              </div>
              <span className="lp-tag">0 leaks</span>
              <svg width="220" height="70" viewBox="0 0 220 70" aria-hidden="true">
                <polyline points={SPARK} fill="none" stroke="#c6f35c" strokeWidth="1.6" />
                <circle cx="90" cy="44" r="2.4" fill="#fff" />
                <circle cx="150" cy="30" r="2.4" fill="#fff" />
                <circle cx="214" cy="10" r="3.4" fill="#c6f35c" />
              </svg>
              <footer>EN · HI · MR · TE · TA</footer>
            </div>
            <ul className="lp-feats">
              {FEATURES.map((feature, index) => (
                <li key={feature}>
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <span>{feature}</span>
                  <span>→</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="lp-prog">
            <i />
          </div>
        </div>
      </section>

      <section className="lp-sol" id="solutions">
        <div className="lp-sol-head">
          <div>
            <span className="lp-chip">Built for the whole cooperative</span>
            <h2>One assistant for farmers, experts and field officers</h2>
          </div>
          <p>
            Answers come from the cooperative&apos;s own tables, live feeds and crop guides, and each one carries its
            source, so anyone can check where a number came from.
          </p>
        </div>
        <div className="lp-cards">
          {CARDS.map((item) => (
            <Link className="lp-sc" href="/login" key={item.label}>
              <div
                className="lp-sc-bg"
                style={{ backgroundImage: `url("${item.image}")`, backgroundPosition: item.position, backgroundSize: item.size }}
              />
              <div className="lp-sc-top">
                <span className="lp-mono">{item.label}</span>
                <i>→</i>
              </div>
              <div className="lp-sc-bottom">
                <h3>
                  {item.title[0]}
                  <br />
                  {item.title[1]}
                </h3>
                <p>{item.body}</p>
              </div>
            </Link>
          ))}
        </div>
        <div className="lp-stats" id="numbers">
          {STATS.map((stat) => (
            <div key={stat.label}>
              <strong>{stat.decimals ? (0).toFixed(stat.decimals) : "0"}</strong>
              <span>{stat.label}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
