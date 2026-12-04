"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  FileText,
  Loader2,
  Paperclip,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import { listDocuments, uploadDocument } from "@/lib/api";
import type { Document } from "@/lib/types";
import { toast } from "sonner";

const DOC_TYPE_OPTIONS = [
  { value: "transcript", label: "Transcript / Mark Sheet" },
  { value: "recommendation", label: "Recommendation Letter" },
  { value: "essay", label: "Essay / SOP" },
  { value: "other", label: "Other" },
];

const DOC_TYPE_LABELS: Record<string, string> = {
  transcript: "Transcript",
  recommendation: "Recommendation",
  essay: "Essay",
  other: "Other",
};

const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".png", ".jpg", ".jpeg"];
const MAX_SIZE_MB = 10;

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

interface Props {
  profileId: string;
}

export function DocumentUpload({ profileId }: Props) {
  const [docs, setDocs] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [docType, setDocType] = useState("other");
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  async function loadDocs() {
    try {
      setLoading(true);
      const data = await listDocuments(profileId);
      setDocs(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadDocs(); }, [profileId]);

  function validateFile(file: File): string | null {
    const ext = "." + file.name.split(".").pop()?.toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      return `File type not allowed. Use: ${ALLOWED_EXTENSIONS.join(", ")}`;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      return `File exceeds ${MAX_SIZE_MB} MB limit.`;
    }
    return null;
  }

  async function handleUpload(file: File) {
    const err = validateFile(file);
    if (err) { toast.error(err); return; }

    setUploading(true);
    try {
      await uploadDocument(profileId, file, docType);
      toast.success(`"${file.name}" uploaded.`);
      await loadDocs();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  function onFileInput(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) handleUpload(file);
  }

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleUpload(file);
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <Paperclip className="h-4 w-4 text-muted-foreground" />
        <span className="font-medium text-sm">Supporting Documents</span>
        <Badge variant="secondary" className="text-xs">{docs.length}</Badge>
      </div>
      <p className="text-xs text-muted-foreground">
        Upload PDF, DOCX, PNG, or JPG — max {MAX_SIZE_MB} MB each.
        These are stored locally and used only to pre-fill scholarship application forms.
      </p>

      {/* Upload area */}
      <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto] gap-2 items-end">
        <div className="space-y-1.5">
          <Label htmlFor="doc_type_select">Document type</Label>
          <Select value={docType} onValueChange={(v) => { if (v) setDocType(v); }}>
            <SelectTrigger id="doc_type_select">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {DOC_TYPE_OPTIONS.map((o) => (
                <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <Button
          type="button"
          variant="outline"
          disabled={uploading}
          onClick={() => fileInputRef.current?.click()}
        >
          {uploading ? (
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <UploadCloud className="mr-2 h-4 w-4" />
          )}
          Choose file
        </Button>
      </div>

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx,.png,.jpg,.jpeg"
        className="hidden"
        onChange={onFileInput}
      />

      {/* Drag-drop zone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        className={`border-2 border-dashed rounded-lg px-4 py-6 text-center text-sm transition-colors cursor-pointer ${
          dragOver
            ? "border-primary bg-primary/5"
            : "border-border text-muted-foreground hover:border-primary/50"
        }`}
        onClick={() => fileInputRef.current?.click()}
      >
        <UploadCloud className="h-5 w-5 mx-auto mb-1.5 opacity-50" />
        Drag a file here or click to select
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 text-destructive text-xs">
          <AlertCircle className="h-3.5 w-3.5" /> {error}
        </div>
      )}

      {/* Document list */}
      {!loading && docs.length > 0 && (
        <>
          <Separator />
          <ul className="space-y-2">
            {docs.map((doc) => (
              <li
                key={doc.id}
                className="flex items-center gap-3 p-2.5 rounded-md border border-border bg-muted/30 text-sm"
              >
                <FileText className="h-4 w-4 shrink-0 text-muted-foreground" />
                <div className="flex-1 min-w-0">
                  <p className="truncate font-medium">{doc.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {DOC_TYPE_LABELS[doc.doc_type] ?? doc.doc_type}
                    {doc.size_bytes != null && ` · ${formatSize(doc.size_bytes)}`}
                  </p>
                </div>
                <Badge variant="outline" className="text-xs shrink-0">
                  {doc.mime_type?.split("/")[1]?.toUpperCase() ?? "FILE"}
                </Badge>
              </li>
            ))}
          </ul>
        </>
      )}

      {!loading && docs.length === 0 && (
        <p className="text-xs text-muted-foreground italic text-center py-2">
          No documents uploaded yet.
        </p>
      )}
    </div>
  );
}
