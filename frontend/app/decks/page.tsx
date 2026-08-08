"use client";

import { useState } from "react";
import { FileStack } from "lucide-react";

import { EmptyState } from "@/components/brand/empty-state";
import { ThemeChip } from "@/components/brand/theme-chip";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useDeck, useDecks } from "@/lib/hooks";
import type { DeckInsightOut } from "@/lib/types";

export default function DecksPage() {
  const { data: decks, isLoading } = useDecks();
  const [selectedDeckId, setSelectedDeckId] = useState<string | null>(null);

  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <header className="mb-8">
        <h1 className="text-3xl font-extrabold tracking-tight text-foreground">Ingested Decks</h1>
        <p className="mt-1 text-muted-foreground">
          Pitch decks processed by Agent 1, along with the marketing intelligence extracted
          from each.
        </p>
      </header>

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full rounded-xl" />
          ))}
        </div>
      ) : !decks || decks.length === 0 ? (
        <EmptyState
          icon={FileStack}
          title="No decks ingested yet"
          description="Run the pipeline with a deck path configured on the backend, or use the CLI's ingest-decks command."
        />
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Filename</TableHead>
              <TableHead>Target company</TableHead>
              <TableHead>Industry</TableHead>
              <TableHead>Status</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {decks.map((deck) => (
              <TableRow
                key={deck.id}
                tabIndex={0}
                role="button"
                aria-label={`View insights for ${deck.filename}`}
                onClick={() => setSelectedDeckId(deck.id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedDeckId(deck.id);
                  }
                }}
                className="cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <TableCell className="font-medium text-foreground">{deck.filename}</TableCell>
                <TableCell className="text-muted-foreground">
                  {deck.target_company ?? "—"}
                </TableCell>
                <TableCell className="text-muted-foreground">
                  {deck.target_industry ?? "—"}
                </TableCell>
                <TableCell>
                  <Badge variant={deck.processed ? "success" : "secondary"}>
                    {deck.processed ? "Processed" : "Pending"}
                  </Badge>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}

      <DeckDetailSheet deckId={selectedDeckId} onOpenChange={(open) => !open && setSelectedDeckId(null)} />
    </div>
  );
}

function DeckDetailSheet({
  deckId,
  onOpenChange,
}: {
  deckId: string | null;
  onOpenChange: (open: boolean) => void;
}) {
  const { data: deck, isLoading } = useDeck(deckId);

  return (
    <Sheet open={!!deckId} onOpenChange={onOpenChange}>
      <SheetContent>
        {isLoading || !deck ? (
          <div className="space-y-4 pt-8">
            <Skeleton className="h-6 w-2/3" />
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
        ) : (
          <>
            <SheetHeader>
              <SheetTitle>{deck.filename}</SheetTitle>
              <SheetDescription>
                {deck.target_company ?? "Unspecified company"} ·{" "}
                {deck.target_industry ?? "Unspecified industry"}
              </SheetDescription>
            </SheetHeader>

            <div className="mt-6 space-y-8">
              {deck.insights.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No marketing insights extracted for this deck yet.
                </p>
              ) : (
                deck.insights.map((insight) => <DeckInsightSection key={insight.id} insight={insight} />)
              )}
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  );
}

function DeckInsightSection({ insight }: { insight: DeckInsightOut }) {
  return (
    <div className="space-y-6">
      {insight.title && (
        <h3 className="text-lg font-bold text-brand-navy">{insight.title}</h3>
      )}

      <ChipSection label="Core offerings" items={insight.core_offerings} />
      <ChipSection label="Value propositions" items={insight.value_propositions} />
      <ChipSection label="Positioning statements" items={insight.positioning_statements} />
      <ChipSection label="Messaging themes" items={insight.messaging_themes} variant="purple" />
      <ChipSection label="Tone descriptors" items={insight.tone_descriptors} variant="navy" />

      {insight.target_audience && (
        <TextSection label="Target audience" text={insight.target_audience} />
      )}
      {insight.visual_style_notes && (
        <TextSection label="Visual style notes" text={insight.visual_style_notes} />
      )}
    </div>
  );
}

function ChipSection({
  label,
  items,
  variant = "default",
}: {
  label: string;
  items: string[];
  variant?: "default" | "navy" | "purple";
}) {
  if (items.length === 0) return null;
  return (
    <div>
      <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">
        {label}
      </h4>
      <div className="flex flex-wrap gap-2">
        {items.map((item, i) => (
          <ThemeChip key={i} variant={variant}>
            {item}
          </ThemeChip>
        ))}
      </div>
    </div>
  );
}

function TextSection({ label, text }: { label: string; text: string }) {
  return (
    <div>
      <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">
        {label}
      </h4>
      <p className="text-sm leading-relaxed text-foreground">{text}</p>
    </div>
  );
}
