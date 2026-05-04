"use client";

import React from "react";
import { motion } from "motion/react";
import { Folder, HeartHandshakeIcon, SparklesIcon } from "lucide-react";
import { cn } from "@/lib/utils";

interface DatabaseWithRestApiProps {
  className?: string;
  circleText?: string;
  badgeTexts?: {
    first: string;
    second: string;
    third: string;
    fourth: string;
  };
  buttonTexts?: {
    first: string;
    second: string;
  };
  title?: string;
  lightColor?: string;
}

const DatabaseWithRestApi = ({
  className,
  circleText,
  badgeTexts,
  buttonTexts,
  title,
  lightColor,
}: DatabaseWithRestApiProps) => {
  return (
    <div
      className={cn(
        "relative flex h-[350px] w-full max-w-[500px] flex-col items-center",
        className
      )}
    >
      {/* SVG Paths */}
      <svg
        className="h-full sm:w-full"
        style={{ color: 'rgba(45,123,110,0.55)' }}
        width="100%"
        height="100%"
        viewBox="0 0 200 100"
      >
        <g
          stroke="currentColor"
          fill="none"
          strokeWidth="0.4"
          strokeDasharray="100 100"
          pathLength="100"
        >
          <path d="M 31 10 v 15 q 0 5 5 5 h 59 q 5 0 5 5 v 10" />
          <path d="M 77 10 v 10 q 0 5 5 5 h 13 q 5 0 5 5 v 10" />
          <path d="M 124 10 v 10 q 0 5 -5 5 h -14 q -5 0 -5 5 v 10" />
          <path d="M 170 10 v 15 q 0 5 -5 5 h -60 q -5 0 -5 5 v 10" />
          <animate
            attributeName="stroke-dashoffset"
            from="100"
            to="0"
            dur="1s"
            fill="freeze"
            calcMode="spline"
            keySplines="0.25,0.1,0.5,1"
            keyTimes="0; 1"
          />
        </g>
        {/* Animated beam dots — travel along each connector path */}
        {[
          { path: '#db-anim-path-1', begin: '0s'    },
          { path: '#db-anim-path-2', begin: '0.35s' },
          { path: '#db-anim-path-3', begin: '0.35s' },
          { path: '#db-anim-path-4', begin: '0s'    },
        ].map(({ path, begin }, i) => (
          <circle key={i} r="2.2" fill="url(#db-beam-grad)" filter="url(#db-beam-glow)">
            <animateMotion dur="1.7s" repeatCount="indefinite" begin={begin} calcMode="spline" keySplines="0.4 0 0.6 1" keyTimes="0;1">
              <mpath {...{ href: path }} />
            </animateMotion>
          </circle>
        ))}
        {/* Badge pills — teal, centered text, no icon to maximise space */}
        <g stroke="none" fill="none">
          {/* First — center x=31 */}
          <g>
            <rect fill="#1A4A40" x="11" y="4" width="40" height="11" rx="5.5" />
            <rect fill="rgba(45,123,110,0.45)" x="11" y="4" width="40" height="11" rx="5.5" />
            <text x="31" y="11.5" fill="rgba(232,245,242,0.95)" stroke="none" fontSize="4.8" fontWeight="500" textAnchor="middle" style={{ fontFamily: 'var(--font-dm-sans), system-ui, sans-serif' }}>
              {badgeTexts?.first || "GET"}
            </text>
          </g>
          {/* Second — center x=77 */}
          <g>
            <rect fill="#1A4A40" x="57" y="4" width="40" height="11" rx="5.5" />
            <rect fill="rgba(45,123,110,0.4)" x="57" y="4" width="40" height="11" rx="5.5" />
            <text x="77" y="11.5" fill="rgba(232,245,242,0.95)" stroke="none" fontSize="4.8" fontWeight="500" textAnchor="middle" style={{ fontFamily: 'var(--font-dm-sans), system-ui, sans-serif' }}>
              {badgeTexts?.second || "POST"}
            </text>
          </g>
          {/* Third — center x=124 */}
          <g>
            <rect fill="#1A4A40" x="104" y="4" width="40" height="11" rx="5.5" />
            <rect fill="rgba(45,123,110,0.4)" x="104" y="4" width="40" height="11" rx="5.5" />
            <text x="124" y="11.5" fill="rgba(232,245,242,0.95)" stroke="none" fontSize="4.8" fontWeight="500" textAnchor="middle" style={{ fontFamily: 'var(--font-dm-sans), system-ui, sans-serif' }}>
              {badgeTexts?.third || "PUT"}
            </text>
          </g>
          {/* Fourth — center x=170 */}
          <g>
            <rect fill="#1A4A40" x="150" y="4" width="40" height="11" rx="5.5" />
            <rect fill="rgba(45,123,110,0.4)" x="150" y="4" width="40" height="11" rx="5.5" />
            <text x="170" y="11.5" fill="rgba(232,245,242,0.95)" stroke="none" fontSize="4.8" fontWeight="500" textAnchor="middle" style={{ fontFamily: 'var(--font-dm-sans), system-ui, sans-serif' }}>
              {badgeTexts?.fourth || "DELETE"}
            </text>
          </g>
        </g>
        <defs>
          {/* Paths referenced by animateMotion beams */}
          <path id="db-anim-path-1" d="M 31 10 v 15 q 0 5 5 5 h 59 q 5 0 5 5 v 10" />
          <path id="db-anim-path-2" d="M 77 10 v 10 q 0 5 5 5 h 13 q 5 0 5 5 v 10" />
          <path id="db-anim-path-3" d="M 124 10 v 10 q 0 5 -5 5 h -14 q -5 0 -5 5 v 10" />
          <path id="db-anim-path-4" d="M 170 10 v 15 q 0 5 -5 5 h -60 q -5 0 -5 5 v 10" />
          {/* Glow filter for beam dots */}
          <filter id="db-beam-glow" x="-300%" y="-300%" width="700%" height="700%">
            <feGaussianBlur stdDeviation="2" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          {/* Green gradient fill for beam dots */}
          <radialGradient id="db-beam-grad" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#B2E8DF" stopOpacity="1" />
            <stop offset="60%" stopColor="#7BC4B8" stopOpacity="0.9" />
            <stop offset="100%" stopColor="#2D7B6E" stopOpacity="0.6" />
          </radialGradient>
          <radialGradient id="db-blue-grad" fx="1">
            <stop offset="0%" stopColor={lightColor || "#2D7B6E"} />
            <stop offset="100%" stopColor="transparent" />
          </radialGradient>
        </defs>
      </svg>

      {/* Main Box */}
      <div className="absolute bottom-10 flex w-full flex-col items-center">
        {/* bottom glow shadow */}
        <div
          className="absolute -bottom-4 h-[100px] w-[62%] rounded-lg"
          style={{ background: 'radial-gradient(ellipse, rgba(45,123,110,0.15) 0%, transparent 70%)' }}
        />

        {/* box title strip */}
        <div
          className="absolute -top-3 z-20 flex items-center justify-center rounded-lg border px-2 py-1 sm:-top-4 sm:py-1.5"
          style={{
            background: 'linear-gradient(135deg, #1A3D37 0%, #245F56 100%)',
            borderColor: 'rgba(45,123,110,0.4)',
            color: 'rgba(232,245,242,0.9)',
          }}
        >
          <SparklesIcon className="size-3" style={{ color: '#7BC4B8' }} />
          <span className="ml-2 text-[10px] font-medium">
            {title ? title : "Data exchange using a customized REST API"}
          </span>
        </div>

        {/* Ripple rings */}
        {[0, 0.65, 1.3, 1.95].map((delay, i) => (
          <motion.div
            key={i}
            className="absolute rounded-full pointer-events-none z-20"
            style={{
              width: '72px',
              height: '72px',
              bottom: '-36px',
              left: '50%',
              marginLeft: '-36px',
              border: '1px solid rgba(45,123,110,0.6)',
              willChange: 'transform, opacity',
            }}
            animate={{ scale: [1, 2.2], opacity: [0.55, 0] }}
            transition={{
              duration: 2.6,
              repeat: Infinity,
              delay,
              ease: 'easeOut',
            }}
          />
        ))}

        {/* Reclaim orchestrator node */}
        <motion.div
          className="absolute -bottom-9 z-30 flex flex-col items-center justify-center rounded-full"
          style={{
            width: '72px',
            height: '72px',
            background: 'linear-gradient(145deg, #1A3D37 0%, #2D7B6E 80%, #3a9e8e 100%)',
            border: '1.5px solid rgba(123,196,184,0.55)',
            color: 'rgba(232,245,242,0.95)',
          }}
          animate={{
            boxShadow: [
              '0 0 18px rgba(45,123,110,0.45), 0 0 40px rgba(45,123,110,0.15)',
              '0 0 28px rgba(45,123,110,0.65), 0 0 60px rgba(45,123,110,0.25)',
              '0 0 18px rgba(45,123,110,0.45), 0 0 40px rgba(45,123,110,0.15)',
            ],
          }}
          transition={{ duration: 2.6, repeat: Infinity, ease: 'easeInOut' }}
        >
          <span style={{
            fontFamily: 'var(--font-dm-sans), system-ui, sans-serif',
            fontWeight: 300,
            fontSize: '11px',
            letterSpacing: '0.02em',
          }}>
            Reclaim
          </span>
        </motion.div>

        {/* inner content box */}
        <div
          className="relative z-10 flex h-[150px] w-full items-center justify-center overflow-hidden rounded-lg shadow-md"
          style={{
            background: 'linear-gradient(160deg, #E8F5F2 0%, #F0FAF8 50%, #EAF7F4 100%)',
            border: '1px solid rgba(45,123,110,0.15)',
          }}
        >
          {/* Claims Store badge */}
          <div
            className="absolute bottom-8 left-12 z-10 h-7 rounded-full px-3 text-xs flex items-center gap-2"
            style={{
              background: 'linear-gradient(135deg, #1A3D37 0%, #245F56 100%)',
              border: '1px solid rgba(45,123,110,0.4)',
              color: 'rgba(232,245,242,0.9)',
            }}
          >
            <HeartHandshakeIcon className="size-4" style={{ color: '#7BC4B8' }} />
            <span>{buttonTexts?.first || "LegionDev"}</span>
          </div>

          {/* Plan Rules badge */}
          <div
            className="absolute right-16 z-10 hidden h-7 rounded-full px-3 text-xs sm:flex items-center gap-2"
            style={{
              background: 'linear-gradient(135deg, #1A3D37 0%, #245F56 100%)',
              border: '1px solid rgba(45,123,110,0.4)',
              color: 'rgba(232,245,242,0.9)',
            }}
          >
            <Folder className="size-4" style={{ color: '#7BC4B8' }} />
            <span>{buttonTexts?.second || "v2_updates"}</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DatabaseWithRestApi;

const DatabaseIcon = ({ x = "0", y = "0" }: { x: string; y: string }) => {
  return (
    <svg
      x={x}
      y={y}
      xmlns="http://www.w3.org/2000/svg"
      width="5"
      height="5"
      viewBox="0 0 24 24"
      fill="none"
      stroke="rgba(123,196,184,0.9)"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <ellipse cx="12" cy="5" rx="9" ry="3" />
      <path d="M3 5V19A9 3 0 0 0 21 19V5" />
      <path d="M3 12A9 3 0 0 0 21 12" />
    </svg>
  );
};
