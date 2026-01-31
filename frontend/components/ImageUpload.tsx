"use client";

import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, Image as ImageIcon } from "lucide-react";
import { cn } from "@/lib/utils";

interface ImageUploadProps {
  onUpload: (file: File) => void;
}

export function ImageUpload({ onUpload }: ImageUploadProps) {
  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      if (acceptedFiles.length > 0) {
        onUpload(acceptedFiles[0]);
      }
    },
    [onUpload]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "image/*": [".jpg", ".jpeg", ".png", ".bmp", ".webp"],
    },
    maxFiles: 1,
    multiple: false,
  });

  return (
    <div
      {...getRootProps()}
      className={cn(
        "relative border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer transition-all duration-300",
        isDragActive
          ? "border-blue-500 bg-blue-50"
          : "border-slate-300 hover:border-blue-400 hover:bg-slate-50"
      )}
    >
      <input {...getInputProps()} />
      
      <div className="flex flex-col items-center gap-4">
        <div
          className={cn(
            "w-20 h-20 rounded-2xl flex items-center justify-center transition-colors",
            isDragActive ? "bg-blue-100" : "bg-slate-100"
          )}
        >
          {isDragActive ? (
            <ImageIcon className="w-10 h-10 text-blue-600" />
          ) : (
            <Upload className="w-10 h-10 text-slate-400" />
          )}
        </div>

        <div>
          <p className="text-lg font-semibold text-slate-700">
            {isDragActive ? "Drop your image here" : "Upload Car Image"}
          </p>
          <p className="text-sm text-slate-500 mt-1">
            Drag & drop or click to select
          </p>
          <p className="text-xs text-slate-400 mt-2">
            Supports: JPG, PNG, BMP, WebP
          </p>
        </div>
      </div>

      {/* Decorative corners */}
      <div className="absolute top-4 left-4 w-8 h-8 border-l-2 border-t-2 border-slate-300 rounded-tl-lg" />
      <div className="absolute top-4 right-4 w-8 h-8 border-r-2 border-t-2 border-slate-300 rounded-tr-lg" />
      <div className="absolute bottom-4 left-4 w-8 h-8 border-l-2 border-b-2 border-slate-300 rounded-bl-lg" />
      <div className="absolute bottom-4 right-4 w-8 h-8 border-r-2 border-b-2 border-slate-300 rounded-br-lg" />
    </div>
  );
}
