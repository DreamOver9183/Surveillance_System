import { type FormEvent, type ReactNode, useId, useRef, useState } from "react";
import { ApiError, messageOf } from "../../api/errors";
import { useCameras, useSaveDevice } from "../../api/queries";
import type { Device, DeviceInput, DeviceStatus } from "../../api/types";
import { BimSelect, useBimHint } from "../building/BimField";
import { MANAGEMENT_LABELS } from "../../lib/status";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";

const TEXT_FIELDS = {
  name: { label: "名稱", hint: "" },
  location: { label: "位置", hint: "例如：1F 北側大廳" },
  ip_address: { label: "IP 位址", hint: "例如：192.168.1.10" },
  mac_address: { label: "MAC 位址", hint: "例如：00:1A:C2:10:00:11" },
  serial_number: { label: "序號", hint: "" },
  model: { label: "型號", hint: "" },
  manufacturer: { label: "製造商", hint: "" },
  manufacture_date: { label: "製造日期", hint: "" },
  warranty_expiry: { label: "保固到期日", hint: "" },
} as const;

type TextField = keyof typeof TEXT_FIELDS;
type Values = Record<TextField, string> & { status: DeviceStatus };

const EMPTY: Values = {
  name: "",
  status: "online",
  location: "",
  ip_address: "",
  mac_address: "",
  serial_number: "",
  model: "",
  manufacturer: "",
  manufacture_date: "",
  warranty_expiry: "",
};

export interface DeviceDraft extends Partial<Values> {
  rtsp_url?: string;
  bim_global_id?: string;
}

interface Props {
  device?: Device;
  /** 新增時預先填入的值 */
  draft?: DeviceDraft;
  onClose: () => void;
  onSaved?: (device: Device) => void;
}

function initialValues(source: Partial<Values> = {}): Values {
  const keys = Object.keys(EMPTY) as (keyof Values)[];
  return Object.fromEntries(keys.map((key) => [key, source[key] ?? EMPTY[key]])) as Values;
}

export function DeviceForm({ device, draft, onClose, onSaved }: Props) {
  const [initial] = useState(() => initialValues(device ?? draft));
  const [values, setValues] = useState(initial);
  // undefined：不變更；null：清除；字串：新網址
  const [rtsp, setRtsp] = useState<string | null | undefined>(device ? undefined : (draft?.rtsp_url ?? ""));
  const initialBim = device?.bim_global_id ?? draft?.bim_global_id ?? null;
  const [bim, setBim] = useState(initialBim);
  const bimHint = useBimHint(bim);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [confirmingDiscard, setConfirmingDiscard] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const save = useSaveDevice();
  const toast = useToast();
  const id = useId();

  const dirty = rtsp !== (device ? undefined : (draft?.rtsp_url ?? "")) || bim !== initialBim || values !== initial;
  const requestClose = () => (dirty ? setConfirmingDiscard(true) : onClose());

  function showErrors(fields: Record<string, string>, message: string) {
    setFieldErrors(fields);
    setFormError(message);
    requestAnimationFrame(() => {
      const target = form.current?.querySelector<HTMLElement>("[aria-invalid=true], [data-form-error]");
      target?.focus();
      target?.scrollIntoView({ block: "center" });
    });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const missing = (Object.keys(TEXT_FIELDS) as TextField[]).filter((name) => !values[name].trim());
    if (missing.length) {
      const fields = Object.fromEntries(missing.map((name) => [name, `請填寫${TEXT_FIELDS[name].label}`]));
      showErrors(fields, "");
      return;
    }

    const input: DeviceInput = { ...values };
    // 留空代表使用共用來源，與「清除」相同
    if (rtsp !== undefined) input.rtsp_url = rtsp?.trim() || null;
    if (bim !== (device?.bim_global_id ?? null)) input.bim_global_id = bim;
    try {
      const saved = await save.mutateAsync({ id: device?.id, input });
      toast(device ? `已儲存「${saved.name}」` : `已新增「${saved.name}」`);
      onSaved?.(saved);
      onClose();
    } catch (error) {
      showErrors(error instanceof ApiError ? error.fields : {}, messageOf(error));
    }
  }

  function field(name: TextField, type = "text"): ReactNode {
    const { label, hint } = TEXT_FIELDS[name];
    return (
      <Field id={`${id}-${name}`} label={label} hint={hint} error={fieldErrors[name]}>
        {(props) => (
          <input
            {...props}
            type={type}
            value={values[name]}
            autoComplete="off"
            onChange={(event) => setValues({ ...values, [name]: event.target.value })}
          />
        )}
      </Field>
    );
  }

  return (
    <Modal title={device ? `編輯「${device.name}」` : "新增攝影機"} kind="drawer" onClose={requestClose} busy={save.isPending}>
      <form ref={form} className="form" onSubmit={submit} noValidate>
        <div className="form-body">
          {formError && (
            <p className="notice notice-bad" role="alert" tabIndex={-1} data-form-error>
              {formError}
            </p>
          )}
          <fieldset>
            <legend>基本資料</legend>
            {field("name")}
            {field("location")}
            <Field
              id={`${id}-status`}
              label="狀態"
              hint="停用或維護中的攝影機不會連線，也不提供影像。"
              error={fieldErrors.status}
            >
              {(props) => (
                <select
                  {...props}
                  value={values.status}
                  onChange={(event) => setValues({ ...values, status: event.target.value as DeviceStatus })}
                >
                  {Object.entries(MANAGEMENT_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field id={`${id}-bim`} label="3D 對應" hint={bimHint} error={fieldErrors.bim_global_id}>
              {(props) => <BimSelect control={props} device={device} value={bim} onChange={setBim} />}
            </Field>
          </fieldset>
          <fieldset>
            <legend>連線</legend>
            <RtspField id={`${id}-rtsp`} device={device} value={rtsp} onChange={setRtsp} error={fieldErrors.rtsp_url} />
            {field("ip_address")}
            {field("mac_address")}
          </fieldset>
          <fieldset>
            <legend>設備資料</legend>
            {field("manufacturer")}
            {field("model")}
            {field("serial_number")}
            {field("manufacture_date", "date")}
            {field("warranty_expiry", "date")}
          </fieldset>
        </div>
        <footer className="modal-actions">
          <button type="button" className="button" onClick={requestClose} disabled={save.isPending}>
            取消
          </button>
          <button type="submit" className="button button-primary" disabled={save.isPending}>
            {save.isPending ? "儲存中" : device ? "儲存變更" : "新增攝影機"}
          </button>
        </footer>
      </form>
      {confirmingDiscard && (
        <ConfirmDialog
          title="放棄未儲存的變更？"
          action="放棄變更"
          onConfirm={onClose}
          onClose={() => setConfirmingDiscard(false)}
        >
          關閉後，這次輸入的內容不會保留。
        </ConfirmDialog>
      )}
    </Modal>
  );
}

export interface ControlProps {
  id: string;
  "aria-invalid": boolean;
  "aria-describedby": string | undefined;
}

interface FieldProps {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  children: (props: ControlProps) => ReactNode;
}

function Field({ id, label, hint, error, children }: FieldProps) {
  const note = error ?? hint;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-invalid": Boolean(error), "aria-describedby": note ? `${id}-note` : undefined })}
      {note && (
        <p id={`${id}-note`} className={error ? "field-error" : "field-hint"}>
          {note}
        </p>
      )}
    </div>
  );
}

interface RtspFieldProps {
  id: string;
  device?: Device;
  value: string | null | undefined;
  onChange: (value: string | null | undefined) => void;
  error?: string;
}

/** 既有網址只顯示遮蔽後的唯讀文字，避免把 *** 當成密碼送回去。 */
function RtspField({ id, device, value, onChange, error }: RtspFieldProps) {
  const { sharedSource } = useCameras();
  const shared = sharedSource ? `共用來源（${sharedSource}）` : "沒有設定共用來源，將無法顯示影像";

  if (typeof value === "string") {
    return (
      <Field id={id} label="RTSP 網址" error={error} hint={`留空則使用：${shared}`}>
        {(props) => (
          <div className="field-row">
            <input
              {...props}
              type="text"
              value={value}
              autoComplete="off"
              spellCheck={false}
              placeholder="rtsp://帳號:密碼@192.168.1.10:554/live"
              onChange={(event) => onChange(event.target.value)}
            />
            {device && (
              <button type="button" className="button" onClick={() => onChange(undefined)}>
                取消更換
              </button>
            )}
          </div>
        )}
      </Field>
    );
  }

  const own = value === undefined ? device?.rtsp_url : null;
  return (
    <div className="field">
      <span className="field-label">RTSP 網址</span>
      <p className="field-readonly">{own ?? shared}</p>
      {value === null && <p className="field-hint">儲存後會清除專屬網址，改用共用來源。</p>}
      <div className="field-buttons">
        <button type="button" className="button" onClick={() => onChange("")}>
          {device?.rtsp_url ? "更換" : "設定專屬網址"}
        </button>
        {own && (
          <button type="button" className="button" onClick={() => onChange(null)}>
            清除
          </button>
        )}
        {value === null && (
          <button type="button" className="button" onClick={() => onChange(undefined)}>
            保留原網址
          </button>
        )}
      </div>
    </div>
  );
}
