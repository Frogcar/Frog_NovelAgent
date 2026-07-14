import { RotateCcw, TriangleAlert } from "lucide-react";
import "./backend-recovery.css";

type BackendRecoveryBannerProps = {
  message: string;
  onRestart: () => void;
  restarting: boolean;
};

export function BackendRecoveryBanner({ message, onRestart, restarting }: BackendRecoveryBannerProps) {
  return (
    <section className="backend-recovery" role="alert">
      <TriangleAlert aria-hidden="true" size={20} />
      <div>
        <h2>{restarting ? "正在恢复本地服务" : "本地服务已中断"}</h2>
        <p>{message} 已经提交的数据仍安全保存在本机，可以重启服务后继续。</p>
      </div>
      <button className="recovery-action" disabled={restarting} onClick={onRestart} type="button">
        <RotateCcw aria-hidden="true" size={16} />
        {restarting ? "正在重启..." : "重启本地服务"}
      </button>
    </section>
  );
}
