import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Pencil, Trash2, CircleHelp } from "lucide-react";

type Options = {
  title: string;
  description?: ReactNode;
  action: string;
  destructive?: boolean;
  initialTitle?: string;
};
type Ask = (options: Options) => Promise<string | null>;
const DialogContext = createContext<Ask | null>(null);

export function useDialog() {
  const ask = useContext(DialogContext);
  if (!ask) throw new Error("DialogProvider is missing");
  return ask;
}

export function DialogProvider({ children }: { children: ReactNode }) {
  const [request, setRequest] = useState<
    (Options & { resolve: (answer: string | null) => void }) | null
  >(null);
  const ask: Ask = (options) =>
    new Promise((resolve) => setRequest({ ...options, resolve }));
  return (
    <DialogContext.Provider value={ask}>
      {children}
      {request && (
        <ActionDialog
          {...request}
          finish={(answer) => {
            setRequest(null);
            request.resolve(answer);
          }}
        />
      )}
    </DialogContext.Provider>
  );
}

function ActionDialog({
  title,
  description,
  action,
  destructive,
  initialTitle,
  finish,
}: Options & { finish: (answer: string | null) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState(initialTitle ?? "");
  const editing = initialTitle !== undefined;
  const Icon = editing ? Pencil : destructive ? Trash2 : CircleHelp;
  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    input.current?.select();
    return () => element.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      className="action-dialog"
      aria-labelledby="action-title"
      aria-describedby={description ? "action-description" : undefined}
      onCancel={(event) => {
        event.preventDefault();
        dialog.current?.close();
      }}
      onClose={(event) =>
        finish(
          event.currentTarget.returnValue === "accept"
            ? editing
              ? value.trim()
              : action
            : null,
        )
      }
    >
      <form method="dialog">
        <div className="row">
          <b className={destructive ? "mini warning-icon" : "mini"}>
            <Icon aria-hidden="true" />
          </b>
          <h2 id="action-title">{title}</h2>
        </div>
        {description && <p id="action-description">{description}</p>}
        {editing && (
          <label>
            Conversation title
            <input
              ref={input}
              maxLength={120}
              required
              value={value}
              onChange={(event) => setValue(event.target.value)}
            />
          </label>
        )}
        <div className="row justify-end">
          <button
            className="button-outline"
            type="button"
            onClick={() => dialog.current?.close()}
          >
            Cancel
          </button>
          <button
            className={destructive ? "primary confirm-delete" : "primary"}
            type="submit"
            value="accept"
            disabled={editing && !value.trim()}
          >
            {action}
          </button>
        </div>
      </form>
    </dialog>
  );
}
