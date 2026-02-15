"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { Card } from "@/components/ui/Card";

interface MaternityScheme {
    id: string;
    schemeName: string;
    benefit: string | null;
    eligibility: string | null;
    documentation: string | null;
    enrolmentSteps: string | null;
    displayOrder: number;
    isActive: boolean;
    createdAt: string;
    updatedAt: string;
}

const EMPTY_FORM = {
    schemeName: "",
    benefit: "",
    eligibility: "",
    documentation: "",
    enrolmentSteps: "",
    displayOrder: 0,
    isActive: true,
};

export default function MaternitySchemesPage() {
    const params = useParams();
    const [schemes, setSchemes] = useState<MaternityScheme[]>([]);
    const [loading, setLoading] = useState(true);
    const [showForm, setShowForm] = useState(false);
    const [editingId, setEditingId] = useState<string | null>(null);
    const [form, setForm] = useState(EMPTY_FORM);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [deletingId, setDeletingId] = useState<string | null>(null);
    const [expandedId, setExpandedId] = useState<string | null>(null);
    const [searchTerm, setSearchTerm] = useState("");

    const loadSchemes = useCallback(async () => {
        try {
            const res = await fetch(`/api/voiceagents/${params.id}/maternity-schemes`);
            if (res.ok) {
                const data = await res.json();
                setSchemes(data);
            }
        } catch (err) {
            console.error("Failed to load maternity schemes:", err);
        }
    }, [params.id]);

    useEffect(() => {
        loadSchemes().finally(() => setLoading(false));
    }, [loadSchemes]);

    const handleAdd = async (e: React.FormEvent) => {
        e.preventDefault();
        setError(null);
        setSaving(true);

        try {
            const res = await fetch(`/api/voiceagents/${params.id}/maternity-schemes`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    ...form,
                    displayOrder: form.displayOrder || schemes.length,
                }),
            });

            if (res.ok) {
                setForm(EMPTY_FORM);
                setShowForm(false);
                await loadSchemes();
            } else {
                const data = await res.json();
                setError(data.error || "Failed to add scheme");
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
                `/api/voiceagents/${params.id}/maternity-schemes/${editingId}`,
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
                await loadSchemes();
            } else {
                const data = await res.json();
                setError(data.error || "Failed to update scheme");
            }
        } catch {
            setError("Network error");
        }
        setSaving(false);
    };

    const handleEdit = (scheme: MaternityScheme) => {
        setEditingId(scheme.id);
        setForm({
            schemeName: scheme.schemeName,
            benefit: scheme.benefit || "",
            eligibility: scheme.eligibility || "",
            documentation: scheme.documentation || "",
            enrolmentSteps: scheme.enrolmentSteps || "",
            displayOrder: scheme.displayOrder,
            isActive: scheme.isActive,
        });
        setShowForm(true);
        setError(null);
    };

    const handleDelete = async (id: string) => {
        if (!confirm("Are you sure you want to delete this scheme?")) return;
        setDeletingId(id);
        try {
            const res = await fetch(
                `/api/voiceagents/${params.id}/maternity-schemes/${id}`,
                { method: "DELETE" }
            );
            if (res.ok) {
                await loadSchemes();
            }
        } catch (err) {
            console.error("Failed to delete scheme:", err);
        }
        setDeletingId(null);
    };

    const handleCancel = () => {
        setShowForm(false);
        setEditingId(null);
        setForm(EMPTY_FORM);
        setError(null);
    };

    const filteredSchemes = schemes.filter(
        (s) =>
            s.schemeName.toLowerCase().includes(searchTerm.toLowerCase()) ||
            (s.benefit || "").toLowerCase().includes(searchTerm.toLowerCase())
    );

    if (loading) return <p className="text-slate-500">Loading govt schemes...</p>;

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-lg font-semibold text-slate-900">Maternity Schemes</h2>
                    <p className="text-sm text-slate-500">
                        {schemes.filter(s => s.isActive).length} active scheme{schemes.filter(s => s.isActive).length !== 1 ? "s" : ""} &middot;
                        Auto-injected into GIVA instructions
                    </p>
                </div>
                <Button
                    onClick={() => {
                        setShowForm(true);
                        setEditingId(null);
                        setForm({ ...EMPTY_FORM, displayOrder: schemes.length });
                    }}
                >
                    + Add Scheme
                </Button>
            </div>

            {/* Add/Edit Form */}
            {showForm && (
                <Card className="p-6 border-indigo-200 bg-indigo-50/30">
                    <form onSubmit={editingId ? handleUpdate : handleAdd} className="space-y-4">
                        <div className="grid gap-4 sm:grid-cols-2">
                            <div>
                                <label className="block text-sm font-medium text-slate-700 mb-1">
                                    Scheme Name *
                                </label>
                                <Input
                                    value={form.schemeName}
                                    onChange={(e) => setForm({ ...form, schemeName: e.target.value })}
                                    placeholder="e.g. NAMO Shree Scheme"
                                    required
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-slate-700 mb-1">
                                    Display Order
                                </label>
                                <Input
                                    type="number"
                                    value={form.displayOrder}
                                    onChange={(e) => setForm({ ...form, displayOrder: parseInt(e.target.value) || 0 })}
                                    min={0}
                                />
                            </div>
                        </div>

                        <div>
                            <label className="block text-sm font-medium text-slate-700 mb-1">Benefit Details</label>
                            <Textarea
                                value={form.benefit}
                                onChange={(e) => setForm({ ...form, benefit: e.target.value })}
                                rows={3}
                                placeholder="₹12,000 provided in multiple instalments..."
                            />
                        </div>

                        <div className="grid gap-4 sm:grid-cols-2">
                            <div>
                                <label className="block text-sm font-medium text-slate-700 mb-1">Eligibility</label>
                                <Textarea
                                    value={form.eligibility}
                                    onChange={(e) => setForm({ ...form, eligibility: e.target.value })}
                                    rows={4}
                                    placeholder="- SC/ST Category\n- NFSA card holder\n- Income < 8 lakh..."
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-slate-700 mb-1">Documentation</label>
                                <Textarea
                                    value={form.documentation}
                                    onChange={(e) => setForm({ ...form, documentation: e.target.value })}
                                    rows={4}
                                    placeholder="- Aadhaar Card\n- Bank Passbook\n- Mamta Card..."
                                />
                            </div>
                        </div>

                        <div>
                            <label className="block text-sm font-medium text-slate-700 mb-1">Enrolment Steps / Milestones</label>
                            <Textarea
                                value={form.enrolmentSteps}
                                onChange={(e) => setForm({ ...form, enrolmentSteps: e.target.value })}
                                rows={4}
                                placeholder="1. Register at PHC\n2. Fill form at Anganwadi..."
                            />
                        </div>

                        <div className="flex items-center gap-2">
                            <input
                                type="checkbox"
                                checked={form.isActive}
                                onChange={(e) => setForm({ ...form, isActive: e.target.checked })}
                                className="rounded border-slate-300"
                            />
                            <span className="text-sm text-slate-700">Active (Visible to Bot)</span>
                        </div>

                        <div className="flex justify-end gap-3 pt-2">
                            <Button type="button" onClick={handleCancel} className="bg-slate-100 text-slate-700 hover:bg-slate-200">
                                Cancel
                            </Button>
                            <Button type="submit" disabled={saving || !form.schemeName.trim()}>
                                {saving ? "Saving..." : editingId ? "Update Scheme" : "Add Scheme"}
                            </Button>
                        </div>
                    </form>
                </Card>
            )}

            {/* Schemes List */}
            <div className="space-y-4">
                {filteredSchemes.map((scheme) => (
                    <Card key={scheme.id} className={`p-5 ${!scheme.isActive ? "opacity-60" : ""}`}>
                        <div className="flex items-start justify-between">
                            <div className="flex-1 space-y-3">
                                <div className="flex items-center gap-3">
                                    <h3 className="font-semibold text-slate-900">{scheme.schemeName}</h3>
                                    {!scheme.isActive && (
                                        <span className="bg-slate-100 text-slate-500 px-2 py-0.5 rounded text-[10px] font-bold uppercase">Inactive</span>
                                    )}
                                </div>

                                {scheme.benefit && (
                                    <div>
                                        <p className="text-[10px] font-bold text-slate-500 uppercase">Benefit</p>
                                        <p className="text-sm text-slate-700">{scheme.benefit}</p>
                                    </div>
                                )}

                                <div className="grid gap-4 sm:grid-cols-2">
                                    {scheme.eligibility && (
                                        <div>
                                            <p className="text-[10px] font-bold text-slate-500 uppercase">Eligibility</p>
                                            <p className="text-xs text-slate-600 whitespace-pre-line">{scheme.eligibility}</p>
                                        </div>
                                    )}
                                    {scheme.documentation && (
                                        <div>
                                            <p className="text-[10px] font-bold text-slate-500 uppercase">Documents</p>
                                            <p className="text-xs text-slate-600 whitespace-pre-line">{scheme.documentation}</p>
                                        </div>
                                    )}
                                </div>
                            </div>

                            <div className="flex items-center gap-2 ml-4">
                                <button onClick={() => handleEdit(scheme)} className="text-xs text-indigo-600 hover:text-indigo-800 font-medium">Edit</button>
                                <button onClick={() => handleDelete(scheme.id)} disabled={deletingId === scheme.id} className="text-xs text-red-500 hover:text-red-700 font-medium">Delete</button>
                            </div>
                        </div>
                    </Card>
                ))}
            </div>
        </div>
    );
}
