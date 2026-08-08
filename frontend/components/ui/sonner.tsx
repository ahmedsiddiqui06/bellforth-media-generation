"use client";

import { Toaster as SonnerToaster, type ToasterProps } from "sonner";

/** Toast notifications, styled to the Bellforth brand palette. */
function Toaster(props: ToasterProps) {
  return (
    <SonnerToaster
      theme="light"
      className="toaster"
      position="bottom-right"
      toastOptions={{
        classNames: {
          toast:
            "rounded-xl border border-border bg-background text-foreground shadow-lg font-sans",
          title: "font-semibold",
          description: "text-muted-foreground",
          actionButton: "bg-brand-purple text-white rounded-full",
          cancelButton: "bg-muted text-muted-foreground rounded-full",
          success: "!border-success/30",
          error: "!border-destructive/30",
        },
      }}
      {...props}
    />
  );
}

export { Toaster };
