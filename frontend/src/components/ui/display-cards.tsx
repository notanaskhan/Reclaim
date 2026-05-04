"use client";

import { cn } from "@/lib/utils";

interface DisplayCardProps {
  className?: string;
  title?: string;
  description?: string;
  date?: string;
  titleClassName?: string;
  patientName?: string;
  memberId?: string;
  provider?: string;
  statusLabel?: string;
  statusClassName?: string;
  diagnosisCode?: string;
  planGroup?: string;
  networkStatus?: string;
  oopImpact?: string;
  compact?: boolean;
}

function DisplayCard({
  className,
  title = "CLM-0000",
  description = "Claim description",
  date = "Just now",
  titleClassName = "text-white",
  patientName = "Patient Name",
  memberId = "MBR-000000",
  provider = "Provider",
  statusLabel,
  statusClassName = "bg-white/10 text-white/60",
  diagnosisCode,
  planGroup,
  networkStatus,
  oopImpact,
  compact = false,
}: DisplayCardProps) {
  return (
    <div
      className={cn(
        "relative flex h-[23rem] w-[20rem] -skew-y-[8deg] select-none flex-col gap-2 rounded-xl border-2 bg-muted/70 backdrop-blur-sm px-4 py-4 transition-all duration-700",
        "hover:border-white/20 hover:bg-muted",
        className
      )}
    >
      {/* Row 1 — Claim ID + status badge */}
      <div className="flex items-center justify-between w-full">
        <p className={cn("text-base font-semibold tracking-tight", titleClassName)}>
          {title}
        </p>
        {statusLabel && (
          <span className={cn("text-[10px] font-medium px-2 py-0.5 rounded-full border shrink-0", statusClassName)}>
            {statusLabel}
          </span>
        )}
      </div>

      {/* Row 2 — Patient name + Member ID */}
      <div className="flex flex-col gap-0.5">
        <p className="text-sm font-medium text-white/85 truncate">{patientName}</p>
        <p className="text-[11px] text-white/45 font-mono">{memberId}</p>
      </div>

      {/* Full detail rows — hidden on compact (back) cards */}
      {!compact && (
        <>
          <div className="h-px bg-white/10 w-full shrink-0" />
          <p className="text-xs text-white/55 truncate">{provider}</p>
          {diagnosisCode && (
            <p className="text-[11px] text-white/40 font-mono truncate">{diagnosisCode}</p>
          )}
          <p className="text-sm text-white/80 font-medium truncate">{description}</p>
          {planGroup && (
            <p className="text-[11px] text-white/35 truncate">{planGroup}</p>
          )}
          <div className="h-px bg-white/[0.07] w-full shrink-0" />
          <div className="flex items-center justify-between w-full">
            {networkStatus && (
              <span className="text-[10px] text-white/40 font-medium">{networkStatus}</span>
            )}
            {oopImpact && (
              <span className="text-[10px] text-white/40 font-mono">{oopImpact}</span>
            )}
          </div>
          <p className="text-[11px] text-white/25 mt-auto">{date}</p>
        </>
      )}
    </div>
  );
}

interface DisplayCardsProps {
  cards?: DisplayCardProps[];
}

export default function DisplayCards({ cards }: DisplayCardsProps) {
  const defaultCards = [
    {
      className:
        "[grid-area:stack] hover:-translate-y-10 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration-700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      className:
        "[grid-area:stack] translate-x-16 translate-y-10 hover:-translate-y-1 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration-700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      className: "[grid-area:stack] translate-x-32 translate-y-20 hover:translate-y-10",
    },
  ];

  const displayCards = cards || defaultCards;

  return (
    <div className="grid [grid-template-areas:'stack'] place-items-center opacity-100 animate-in fade-in-0 duration-700">
      {displayCards.map((cardProps, index) => (
        <DisplayCard key={index} {...cardProps} />
      ))}
    </div>
  );
}
