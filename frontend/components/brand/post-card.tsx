"use client";

import { useState } from "react";
import { Check, Loader2, Pencil, X } from "lucide-react";
import { toast } from "sonner";

import { PlatformBadge } from "@/components/brand/platform-badge";
import { StatusBadge } from "@/components/brand/status-badge";
import { ThemeChip } from "@/components/brand/theme-chip";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { getGeneratedPostMockupUrl } from "@/lib/api";
import {
  useApproveGeneratedPost,
  useRejectGeneratedPost,
  useUpdateGeneratedPost,
} from "@/lib/hooks";
import { cn } from "@/lib/utils";
import type { GeneratedPostOut } from "@/lib/types";

const STATUS_BORDER: Record<GeneratedPostOut["status"], string> = {
  draft: "border-l-4 border-l-transparent",
  approved: "border-l-4 border-l-success",
  rejected: "border-l-4 border-l-destructive",
  published: "border-l-4 border-l-brand-navy",
};

/** A single generated post: copy, hashtags, image brief, mockup preview, and review actions. */
export function PostCard({ post }: { post: GeneratedPostOut }) {
  const [isEditing, setIsEditing] = useState(false);
  const [draftCopy, setDraftCopy] = useState(post.post_copy);
  const [rejectOpen, setRejectOpen] = useState(false);
  const [rejectNote, setRejectNote] = useState("");

  const approve = useApproveGeneratedPost();
  const reject = useRejectGeneratedPost();
  const update = useUpdateGeneratedPost();

  const handleApprove = () => {
    toast.promise(approve.mutateAsync(post.id), {
      loading: "Approving…",
      success: "Post approved.",
      error: "Couldn't approve this post.",
    });
  };

  const handleReject = () => {
    if (!rejectNote.trim()) return;
    toast.promise(
      reject.mutateAsync({ id: post.id, payload: { review_notes: rejectNote.trim() } }),
      {
        loading: "Rejecting…",
        success: "Post rejected.",
        error: "Couldn't reject this post.",
      }
    );
    setRejectOpen(false);
    setRejectNote("");
  };

  const handleSaveEdit = () => {
    if (!draftCopy.trim() || draftCopy === post.post_copy) {
      setIsEditing(false);
      return;
    }
    toast.promise(
      update.mutateAsync({ id: post.id, payload: { post_copy: draftCopy.trim() } }),
      {
        loading: "Saving…",
        success: "Post copy updated.",
        error: "Couldn't save changes.",
      }
    );
    setIsEditing(false);
  };

  return (
    <Card className={cn(STATUS_BORDER[post.status])}>
      <CardContent className="flex h-full flex-col gap-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <PlatformBadge platform={post.platform} />
            <StatusBadge status={post.status} />
          </div>
          {post.status === "draft" && !isEditing && (
            <button
              type="button"
              onClick={() => setIsEditing(true)}
              className="inline-flex items-center gap-1 rounded-full p-1.5 text-muted-foreground transition-colors hover:bg-brand-bg hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label="Edit post copy"
            >
              <Pencil className="h-4 w-4" />
            </button>
          )}
        </div>

        {isEditing ? (
          <div className="space-y-2">
            <Label htmlFor={`edit-${post.id}`} className="sr-only">
              Edit post copy
            </Label>
            <Textarea
              id={`edit-${post.id}`}
              value={draftCopy}
              onChange={(e) => setDraftCopy(e.target.value)}
              rows={4}
              autoFocus
            />
            <div className="flex justify-end gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setDraftCopy(post.post_copy);
                  setIsEditing(false);
                }}
              >
                <X className="h-4 w-4" /> Cancel
              </Button>
              <Button size="sm" onClick={handleSaveEdit} disabled={update.isPending}>
                {update.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Check className="h-4 w-4" />
                )}
                Save
              </Button>
            </div>
          </div>
        ) : (
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-foreground">
            {post.post_copy}
          </p>
        )}

        {post.hashtags.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {post.hashtags.map((tag, i) => (
              <ThemeChip key={i} variant="purple">
                {tag}
              </ThemeChip>
            ))}
          </div>
        )}

        {post.responding_to_theme && (
          <p className="text-xs text-muted-foreground">
            <span className="font-semibold text-foreground">Responding to:</span>{" "}
            {post.responding_to_theme}
          </p>
        )}

        {post.image_brief && (
          <div className="rounded-xl bg-brand-bg p-3">
            <h4 className="mb-1 text-xs font-bold uppercase tracking-wide text-muted-foreground">
              Image brief
            </h4>
            <p className="text-xs leading-relaxed text-foreground/80">{post.image_brief}</p>
          </div>
        )}

        {post.has_mockup && (
          <div className="overflow-hidden rounded-xl border border-border">
            <div className="border-b border-border bg-brand-bg px-3 py-1.5 text-xs font-bold uppercase tracking-wide text-muted-foreground">
              Sample brand mockup
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element -- remote SVG served by the API, not a static asset next/image can optimize */}
            <img
              src={getGeneratedPostMockupUrl(post.id)}
              alt={`Sample on-brand visual mockup for the ${post.platform} post`}
              className="w-full"
            />
          </div>
        )}

        {post.status === "rejected" && post.review_notes && (
          <p className="rounded-lg bg-destructive/5 p-3 text-xs text-destructive">
            <span className="font-semibold">Rejection note:</span> {post.review_notes}
          </p>
        )}

        {post.status === "draft" && (
          <div className="mt-auto flex gap-2 border-t border-border pt-4">
            <Button
              size="sm"
              className="flex-1"
              onClick={handleApprove}
              disabled={approve.isPending}
            >
              {approve.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
              Approve
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="flex-1"
              onClick={() => setRejectOpen(true)}
            >
              <X className="h-4 w-4" /> Reject
            </Button>
          </div>
        )}
      </CardContent>

      <Dialog open={rejectOpen} onOpenChange={setRejectOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Reject this post</DialogTitle>
            <DialogDescription>
              Add a note explaining why -- it&apos;s saved with the post for future reference.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <Label htmlFor={`reject-note-${post.id}`}>Reason (required)</Label>
            <Textarea
              id={`reject-note-${post.id}`}
              value={rejectNote}
              onChange={(e) => setRejectNote(e.target.value)}
              placeholder="e.g. too close to a competitor&apos;s angle"
              rows={3}
              autoFocus
            />
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setRejectOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleReject}
              disabled={!rejectNote.trim() || reject.isPending}
            >
              {reject.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Reject post
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
