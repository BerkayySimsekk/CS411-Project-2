import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";

interface Notification {
  id: number;
  message: string;
  created_at: string;
  read_at: string | null;
}

export function NotificationsPage() {
  const { user } = useAuth();
  return user ? <NotificationInbox key={user.id} userId={user.id} /> : null;
}

function NotificationInbox({ userId }: { userId: number }) {
  const queryClient = useQueryClient();
  const queryKey = ["ai-automation", "notifications", userId];
  const inbox = useQuery({
    queryKey,
    queryFn: ({ signal }) => apiFetch<Notification[]>("/ai/notifications", { signal }),
  });
  const markRead = useMutation({
    mutationFn: (id: number) =>
      apiFetch<Notification>(`/ai/notifications/${id}/read`, { method: "PATCH" }),
    onSuccess: (updated) => {
      queryClient.setQueryData<Notification[]>(queryKey, (previous) =>
        previous?.map((item) => (item.id === updated.id ? updated : item))
      );
      return queryClient.invalidateQueries({ queryKey });
    },
  });

  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <h1 className="text-2xl font-bold text-slate-800">Notifications</h1>
      {inbox.isPending && <p role="status">Loading notifications…</p>}
      {inbox.isError && (
        <p role="alert" className="text-sm text-red-700">
          Could not load notifications.{" "}
          <button type="button" className="font-semibold underline" onClick={() => void inbox.refetch()}>
            Try again
          </button>
        </p>
      )}
      {markRead.isError && (
        <p role="alert" className="text-sm text-red-700">
          Could not mark the notification as read. Please try again.
        </p>
      )}
      {inbox.isSuccess && inbox.data.length === 0 && (
        <p className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
          You have no notifications.
        </p>
      )}
      {!!inbox.data?.length && (
        <ul className="space-y-3">
          {inbox.data.map((notification) => (
            <li
              key={notification.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5"
            >
              <div className="min-w-0">
                <p className="text-sm text-slate-800">{notification.message}</p>
                <time dateTime={notification.created_at} className="mt-1 block text-xs text-slate-600">
                  {notification.created_at.slice(0, 10)}
                </time>
              </div>
              {notification.read_at ? (
                <span className="text-sm text-slate-600">Read</span>
              ) : (
                <button
                  type="button"
                  disabled={markRead.isPending}
                  onClick={() => markRead.mutate(notification.id)}
                  className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  {markRead.isPending && markRead.variables === notification.id ? "Saving…" : "Mark as read"}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
