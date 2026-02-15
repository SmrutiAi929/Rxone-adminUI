"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { Card } from "@/components/ui/Card";

interface SkillProgram {
  id: string;
  programName: string;
  shortName: string | null;
  description: string | null;
  benefits: string | null;
  eligibility: string | null;
  howToApply: string | null;
  displayOrder: number;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

const EMPTY_FORM = {
  programName: "",
  shortName: "",
  description: "",
  benefits: "",
  eligibility: "",
  howToApply: "",
  displayOrder: 0,
  isActive: true,
};

export default function SkillProgramsPage() {
  const params = useParams();
  const [programs, setPrograms] = useState<SkillProgram[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");

  const loadPrograms = useCallback(async () => {
    try {
      const res = await fetch(`/api/voiceagents/${params.id}/skill-programs`);
      if (res.ok) {
        const data = await res.json();
        setPrograms(data);
      }
    } catch (err) {
      console.error("Failed to load skill programs:", err);
    }
  }, [params.id]);

  useEffect(() => {
    loadPrograms().finally(() => setLoading(false));
  }, [loadPrograms]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const res = await fetch(`/api/voiceagents/${params.id}/skill-programs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          displayOrder: form.displayOrder ?? programs.length,
        }),
      });
      if (res.ok) {
        setForm(EMPTY_FORM);
        setShowForm(false);
        await loadPrograms();
      } else {
        const data = await res.json();
        setError(data.error || "Failed to add program");
      }
    } catch {
      setError("Network error");
    }
    setSaving(false);
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingId) return;
    setError(null);
    setSaving(true);
    try {
      const res = await fetch(
        `/api/voiceagents/${params.id}/skill-programs/${editingId}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(form),
        }
      );
      if (res.ok) {
        setForm(EMPTY_FORM);
        setEditingId(null);
        setShowForm(false);
        await loadPrograms();
      } else {
        const data = await res.json();
        setError(data.error || "Failed to update program");
      }
    } catch {
      setError("Network error");
    }
    setSaving(false);
  };

  const handleEdit = (program: SkillProgram) => {
    setEditingId(program.id);
    setForm({
      programName: program.programName,
      shortName: program.shortName || "",
      description: program.description || "",
      benefits: program.benefits || "",
      eligibility: program.eligibility || "",
      howToApply: program.howToApply || "",
      displayOrder: program.displayOrder,
      isActive: program.isActive,
    });
    setShowForm(true);
    setError(null);
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to delete this skill program?")) return;
    setDeletingId(id);
    try {
      const res = await fetch(
        `/api/voiceagents/${params.id}/skill-programs/${id}`,
        { method: "DELETE" }
      );
      if (res.ok) await loadPrograms();
    } catch (err) {
      console.error("Failed to delete program:", err);
    }
    setDeletingId(null);
  };

  const handleCancel = () => {
    setShowForm(false);
    setEditingId(null);
    setForm(EMPTY_FORM);
    setError(null);
  };

  const filteredPrograms = programs.filter(
    (p) =>
      p.programName.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (p.shortName || "").toLowerCase().includes(searchTerm.toLowerCase())
  );
  const activeCount = programs.filter((p) => p.isActive).length;

  if (loading) return <p className="text-slate-500">Loading skill programs...</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Skill Programs</h2>
          <p className="text-sm text-slate-500">
            {activeCount} active program{activeCount !== 1 ? "s" : ""} &middot; Auto-injected into GSDM (Saarthi) instructions
          </p>
        </div>
        <Button
          onClick={() => {
            setShowForm(true);
            setEditingId(null);
            setForm({ ...EMPTY_FORM, displayOrder: programs.length });
          }}
        >
          + Add Program
        </Button>
      </div>

      {showForm && (
        <Card className="p-6 border-indigo-200 bg-indigo-50/30">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">
            {editingId ? "Edit Skill Program" : "Add New Skill Program"}
          </h3>
          {error && (
            <div className="mb-4 rounded-md bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}
          <form onSubmit={editingId ? handleUpdate : handleAdd} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Program Name *</label>
                <Input
                  value={form.programName}
                  onChange={(e) => setForm({ ...form, programName: e.target.value })}
                  placeholder="e.g. PMKVY"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Short Name</label>
                <Input
                  value={form.shortName}
                  onChange={(e) => setForm({ ...form, shortName: e.target.value })}
                  placeholder="e.g. PMKVY"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Description</label>
              <Textarea
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                rows={3}
                placeholder="Short description of the program"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Benefits</label>
              <Textarea
                value={form.benefits}
                onChange={(e) => setForm({ ...form, benefits: e.target.value })}
                rows={2}
                placeholder="Key benefits (free training, certification, placement...)"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Eligibility</label>
              <Textarea
                value={form.eligibility}
                onChange={(e) => setForm({ ...form, eligibility: e.target.value })}
                rows={2}
                placeholder="Age, education, documents required"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">How to Apply</label>
              <Textarea
                value={form.howToApply}
                onChange={(e) => setForm({ ...form, howToApply: e.target.value })}
                rows={3}
                placeholder="Portals, registration steps, documents"
              />
            </div>
            <div className="flex items-center gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Display Order</label>
                <Input
                  type="number"
                  value={form.displayOrder}
                  onChange={(e) => setForm({ ...form, displayOrder: parseInt(e.target.value) || 0 })}
                  min={0}
                />
              </div>
              <div className="flex items-center gap-2 pt-6">
                <input
                  type="checkbox"
                  checked={form.isActive}
                  onChange={(e) => setForm({ ...form, isActive: e.target.checked })}
                  className="rounded border-slate-300"
                />
                <span className="text-sm text-slate-700">Active (visible to bot)</span>
              </div>
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <Button type="button" onClick={handleCancel} className="bg-slate-100 text-slate-700 hover:bg-slate-200">
                Cancel
              </Button>
              <Button type="submit" disabled={saving || !form.programName.trim()}>
                {saving ? "Saving..." : editingId ? "Update" : "Add Program"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      <div className="space-y-4">
        {filteredPrograms.length === 0 ? (
          <Card className="p-8 text-center text-slate-500">
            No skill programs yet. Add one to inject into GSDM instructions.
          </Card>
        ) : (
          filteredPrograms.map((program) => (
            <Card key={program.id} className={`p-5 ${!program.isActive ? "opacity-60" : ""}`}>
              <div className="flex items-start justify-between">
                <div className="flex-1 space-y-2">
                  <div className="flex items-center gap-3">
                    <h3 className="font-semibold text-slate-900">{program.programName}</h3>
                    {program.shortName && (
                      <span className="text-sm text-slate-500">({program.shortName})</span>
                    )}
                    {!program.isActive && (
                      <span className="bg-slate-100 text-slate-500 px-2 py-0.5 rounded text-[10px] font-bold uppercase">Inactive</span>
                    )}
                  </div>
                  {program.description && (
                    <p className="text-sm text-slate-600 line-clamp-2">{program.description}</p>
                  )}
                  {expandedId === program.id && (
                    <div className="mt-3 pt-3 border-t border-slate-100 space-y-2 text-sm text-slate-600">
                      {program.benefits && (
                        <div>
                          <span className="font-medium text-slate-500">Benefits: </span>
                          {program.benefits}
                        </div>
                      )}
                      {program.eligibility && (
                        <div>
                          <span className="font-medium text-slate-500">Eligibility: </span>
                          {program.eligibility}
                        </div>
                      )}
                      {program.howToApply && (
                        <div>
                          <span className="font-medium text-slate-500">How to apply: </span>
                          {program.howToApply}
                        </div>
                      )}
                    </div>
                  )}
                </div>
                <div className="flex items-center gap-2 ml-4">
                  <button
                    type="button"
                    onClick={() => setExpandedId(expandedId === program.id ? null : program.id)}
                    className="text-xs text-indigo-600 hover:text-indigo-800 font-medium"
                  >
                    {expandedId === program.id ? "Hide details" : "Show details"}
                  </button>
                  <button onClick={() => handleEdit(program)} className="text-xs text-indigo-600 hover:text-indigo-800 font-medium">Edit</button>
                  <button onClick={() => handleDelete(program.id)} disabled={deletingId === program.id} className="text-xs text-red-500 hover:text-red-700 font-medium">Delete</button>
                </div>
              </div>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
