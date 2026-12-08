/**
 * LetterComposerCard — type a letter and download it on the Phoenix-Atlas letterhead (PDF or Word).
 * Draft auto-saves on this device so nothing is lost if the page reloads.
 */
import { useEffect, useRef, useState } from "react";
import { View, Text, TextInput, Pressable, Platform, ActivityIndicator } from "react-native";
import * as FileSystem from "expo-file-system/legacy";
import * as Sharing from "expo-sharing";
import { Ionicons } from "@expo/vector-icons";
import { API_BASE, getToken, refreshAccessToken } from "@/src/lib/api";
import { storage } from "@/src/utils/storage";
import { colors } from "@/src/lib/theme";
import { s } from "./styles";

const DRAFT_KEY = "admin_letter_draft";
type Letter = { recipient: string; subject: string; salutation: string; body: string; signoff: string; signer_name: string; signer_title: string };
const EMPTY: Letter = {
  recipient: "", subject: "", salutation: "", body: "",
  signoff: "Yours sincerely,", signer_name: "Umar Sani", signer_title: "Founder & CEO, Phoenix-Atlas Technologies Ltd",
};

const blobToBase64 = (blob: Blob) => new Promise<string>((resolve, reject) => {
  const r = new FileReader();
  r.onload = () => resolve(String(r.result).split(",")[1] || "");
  r.onerror = () => reject(new Error("Couldn't read the file"));
  r.readAsDataURL(blob);
});

export function LetterComposerCard() {
  const [l, setL] = useState<Letter>(EMPTY);
  const [busy, setBusy] = useState<"pdf" | "docx" | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const loaded = useRef(false);

  useEffect(() => {
    storage.getItem<Letter | null>(DRAFT_KEY, null).then((d) => { if (d) setL({ ...EMPTY, ...d }); loaded.current = true; });
  }, []);
  useEffect(() => { if (loaded.current) storage.setItem(DRAFT_KEY, l); }, [l]);

  const set = (k: keyof Letter) => (v: string) => setL((x) => ({ ...x, [k]: v }));
  const field = (k: keyof Letter, label: string, placeholder: string, lines = 1) => (
    <>
      <Text style={s.inputLabel}>{label}</Text>
      <TextInput
        testID={`letter-${k}`} value={l[k]} onChangeText={set(k)} placeholder={placeholder}
        placeholderTextColor={colors.onSurfaceTertiary} multiline={lines > 1}
        style={[s.input, { minHeight: 44, marginBottom: 12 }, lines > 1 && { minHeight: lines * 20, textAlignVertical: "top" }]}
      />
    </>
  );

  const download = async (format: "pdf" | "docx") => {
    if (!l.body.trim()) { setMsg({ ok: false, text: "Type the body of your letter first." }); return; }
    setBusy(format); setMsg(null);
    try {
      const post = (token: string | null) => fetch(`${API_BASE}/api/admin/letter`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ ...l, format }),
      });
      let res = await post(await getToken());
      if (res.status === 401) {
        // Access token expired mid-session — refresh once and retry.
        const fresh = await refreshAccessToken();
        if (fresh) res = await post(fresh);
      }
      if (!res.ok) throw new Error(res.status === 403 ? "Admins only" : `HTTP ${res.status}`);
      const name = (res.headers.get("content-disposition")?.match(/filename="([^"]+)"/)?.[1]) || `Phoenix-Atlas-Letter.${format}`;
      const blob = await res.blob();
      if (Platform.OS === "web") {
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      } else {
        const uri = `${FileSystem.documentDirectory}${name}`;
        await FileSystem.writeAsStringAsync(uri, await blobToBase64(blob), { encoding: FileSystem.EncodingType.Base64 });
        if (await Sharing.isAvailableAsync()) await Sharing.shareAsync(uri, { dialogTitle: name });
      }
      setMsg({ ok: true, text: `Downloaded ${name}` });
    } catch (e: any) {
      setMsg({ ok: false, text: `Download failed (${e.message}). Please try again.` });
    } finally { setBusy(null); }
  };

  const btn = (format: "pdf" | "docx", label: string) => (
    <Pressable testID={`letter-download-${format}`} disabled={!!busy} onPress={() => download(format)}
      style={({ pressed }) => [s.sendBtn, { flex: 1 }, (pressed || !!busy) && { opacity: 0.7 }]}>
      {busy === format ? <ActivityIndicator color={colors.onBrand} /> : <Text style={s.sendBtnText}>{label}</Text>}
    </Pressable>
  );

  return (
    <View style={s.card} testID="letter-composer">
      <Text style={s.cardTitle}>Write a letter</Text>
      <Text style={s.subtle}>Type your letter and download it on the Phoenix-Atlas letterhead. Long letters flow onto extra pages automatically. Your draft is saved on this device.</Text>
      {field("recipient", "To", "Recipient name\nJob title\nCompany\nAddress", 4)}
      {field("subject", "Subject (optional)", "e.g. Partnership enquiry")}
      {field("salutation", "Greeting", "Dear Ms Smith,")}
      {field("body", "Letter", "Write your letter here. Leave a blank line between paragraphs.", 10)}
      {field("signoff", "Sign-off", "Yours sincerely,")}
      {field("signer_name", "Signed by", "Umar Sani")}
      {field("signer_title", "Title", "Founder & CEO, Phoenix-Atlas Technologies Ltd")}
      <View style={{ flexDirection: "row", gap: 8, marginTop: 4 }}>
        {btn("pdf", "Download PDF")}
        {btn("docx", "Download Word")}
      </View>
      {msg && <Text testID="letter-result" style={[s.sendResult, msg.ok ? s.sendResultOk : s.sendResultErr]}>{msg.text}</Text>}
      <Pressable testID="letter-clear" onPress={() => { setL(EMPTY); setMsg(null); }} style={{ alignSelf: "center", padding: 10, minHeight: 44, flexDirection: "row", alignItems: "center", gap: 6 }}>
        <Ionicons name="refresh-outline" size={14} color={colors.onSurfaceTertiary} />
        <Text style={{ fontSize: 12, color: colors.onSurfaceTertiary }}>Start a new letter</Text>
      </Pressable>
    </View>
  );
}
