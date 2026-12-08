/**
 * LetterheadCard — reusable letterhead template downloads (DOCX + PDF).
 */
import { useState } from "react";
import { View, Text, Pressable, Linking, Platform, ActivityIndicator } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { API_BASE } from "@/src/lib/api";
import { colors } from "@/src/lib/theme";
import { s } from "./styles";

export function LetterheadCard() {
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  // Web: fetch the file and save it via a blob link — window.open popups are
  // blocked on iPhone Safari / installed web apps, so the download silently failed.
  const open = async (ext: "pdf" | "docx") => {
    const url = `${API_BASE}/api/letterhead.${ext}`;
    setErr(null);
    if (Platform.OS !== "web") { Linking.openURL(url).catch(() => setErr("Couldn't open the file.")); return; }
    setBusy(ext);
    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blobUrl = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = blobUrl; a.download = `Phoenix-Atlas-Letterhead.${ext}`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
    } catch (e: any) {
      setErr(`Download failed (${e.message}). Please try again.`);
    } finally { setBusy(null); }
  };
  const icon = (ext: string) => busy === ext
    ? <ActivityIndicator size="small" color={colors.brand} />
    : <Ionicons name="download-outline" size={16} color={colors.onSurfaceTertiary} />;
  return (
    <View style={s.card}>
      <Text style={s.cardTitle}>Company letterhead</Text>
      <Text style={s.subtle}>
        Download your branded Phoenix-Atlas letterhead. The DOCX
        is editable in Word Online — drop it in OneDrive and the gold
        header + Companies House footer repeat on every page you add.
      </Text>
      <Pressable testID="letterhead-docx" style={s.toolRow} disabled={!!busy} onPress={() => open("docx")}>
        <Ionicons name="document-text-outline" size={18} color={colors.brand} />
        <View style={{ flex: 1 }}>
          <Text style={s.toolTitle}>Editable Word template (.docx)</Text>
          <Text style={s.toolSub}>Save to OneDrive · type over the placeholders</Text>
        </View>
        {icon("docx")}
      </Pressable>
      <Pressable testID="letterhead-pdf" style={s.toolRow} disabled={!!busy} onPress={() => open("pdf")}>
        <Ionicons name="document-outline" size={18} color={colors.brand} />
        <View style={{ flex: 1 }}>
          <Text style={s.toolTitle}>Print-ready A4 PDF</Text>
          <Text style={s.toolSub}>Overlay in Pages/Word or print and sign</Text>
        </View>
        {icon("pdf")}
      </Pressable>
      {err && <Text style={{ color: colors.error, fontSize: 12, marginTop: 8 }}>{err}</Text>}
    </View>
  );
}
