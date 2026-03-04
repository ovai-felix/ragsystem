"use client";

import { useState, useRef } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { uploadFile } from "@/lib/api";

const ACCEPTED =
  ".pdf,.txt,.md,.html,.docx,.xlsx,.csv,.pptx,.rtf,.epub,.odt,.eml,.msg,.json,.xml,.png,.jpg,.jpeg,.tiff,.bmp,.webp";

interface FileUploadProps {
  token: string;
  onUploadComplete: () => void;
  vertical?: string;
}

export function FileUpload({ token, onUploadComplete, vertical }: FileUploadProps) {
  const [uploading, setUploading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  async function handleUpload() {
    const file = inputRef.current?.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const res = await uploadFile(file, token, vertical);
      if (res.warning) {
        toast.warning(`${res.filename}: ${res.warning}`);
      } else {
        toast.success(`Ingested ${res.filename} (${res.chunks_created} chunks)`);
      }
      onUploadComplete();
    } catch {
      toast.error("Upload failed");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">Upload Document</p>
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED}
        className="block w-full text-xs file:mr-2 file:rounded file:border-0 file:bg-primary file:px-2 file:py-1 file:text-xs file:text-primary-foreground"
      />
      <Button
        onClick={handleUpload}
        size="sm"
        className="w-full"
        disabled={uploading}
      >
        {uploading ? "Uploading..." : "Ingest"}
      </Button>
    </div>
  );
}
