"""患者腕带扫码动线重构与等待时间分析系统 - CLI 入口"""
import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeRemainingColumn
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

from src.data_importer import DataImporter
from src.patient_journey_builder import PatientJourneyBuilder
from src.wait_time_analyzer import WaitTimeAnalyzer
from src.bottleneck_detector import BottleneckDetector
from src.report_generator import ReportGenerator

console = Console()


def cmd_import(args):
    """导入数据命令"""
    importer = DataImporter()
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]正在导入数据...", total=100)
        df = importer.load_all(
            access_path=args.access,
            checkin_path=args.checkin,
            scan_path=args.scan,
        )
        progress.update(task, advance=50)
        output_path = args.output or "merged_data.csv"
        df.to_csv(output_path, index=False)
        progress.update(task, advance=50)

    console.print(f"[green]✓[/green] 成功导入 [bold]{len(df)}[/bold] 条记录 → [cyan]{output_path}[/cyan]")
    if args.verbose:
        console.print(f"  [dim]门禁: {args.access or '未提供'}, 签到机: {args.checkin or '未提供'}, 检查室: {args.scan or '未提供'}[/dim]")
    return df


def cmd_journey(args):
    """构建动线命令"""
    importer = DataImporter()
    builder = PatientJourneyBuilder()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task1 = progress.add_task("[cyan]正在加载数据...", total=100)
        df = importer.load_all(
            access_path=args.access,
            checkin_path=args.checkin,
            scan_path=args.scan,
        )
        progress.update(task1, advance=40)

        task2 = progress.add_task("[cyan]正在构建患者动线...", total=100)
        journeys = builder.build_journey(df)
        progress.update(task2, advance=60)

        output_path = args.output or "journeys.json"

        # 序列化为可 JSON 序列化的格式
        journey_data = []
        for j in journeys:
            journey_data.append({
                "patient_id": j.patient_id,
                "scans": [
                    {
                        "patient_id": s.patient_id,
                        "timestamp": s.timestamp.isoformat() if hasattr(s.timestamp, 'isoformat') else str(s.timestamp),
                        "location": s.location,
                        "event_type": s.event_type,
                        "door_id": s.door_id,
                        "department": s.department,
                        "checkin_type": s.checkin_type,
                        "scan_room": s.scan_room,
                        "scan_item": s.scan_item,
                        "campus_id": s.campus_id,
                    }
                    for s in j.scans
                ],
                "derived": j.derived,
            })

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(journey_data, f, ensure_ascii=False, indent=2)

    console.print(f"[green]✓[/green] 成功构建 [bold]{len(journeys)}[/bold] 条患者动线 → [cyan]{output_path}[/cyan]")
    if args.verbose:
        # 显示详细统计
        total_scans = sum(len(j.scans) for j in journeys)
        console.print(f"  [dim]患者数: {len(journeys)}, 总刷卡记录: {total_scans}[/dim]")
    return journeys


def cmd_wait(args):
    """计算等待时间命令"""
    importer = DataImporter()
    builder = PatientJourneyBuilder()
    analyzer = WaitTimeAnalyzer()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task1 = progress.add_task("[cyan]正在加载数据...", total=100)
        df = importer.load_all(
            access_path=args.access,
            checkin_path=args.checkin,
            scan_path=args.scan,
        )
        progress.update(task1, advance=30)

        task2 = progress.add_task("[cyan]正在构建患者动线...", total=100)
        journeys = builder.build_journey(df)
        progress.update(task2, advance=30)

        task3 = progress.add_task("[cyan]正在计算等待时间...", total=100)
        wait_stats = analyzer.calculate_wait_by_location(journeys)
        progress.update(task3, advance=40)

        output_path = args.output or "wait_stats.csv"
        wait_stats.to_csv(output_path, index=False)

    console.print(f"[green]✓[/green] 等待时间统计已生成 → [cyan]{output_path}[/cyan]")
    if args.verbose:
        # 用 Rich 表格输出详细统计
        table = Table(title="[bold]等待时间统计详情[/bold]")
        table.add_column("地点", style="cyan")
        table.add_column("平均等待(分钟)", justify="right", style="yellow")
        table.add_column("中位等待(分钟)", justify="right", style="yellow")
        table.add_column("异常比例", justify="right", style="red")
        for _, row in wait_stats.iterrows():
            table.add_row(
                str(row.get("location", "")),
                f"{row.get('mean_wait', 0):.1f}",
                f"{row.get('median_wait', 0):.1f}",
                f"{row.get('anomaly_ratio', 0):.1%}"
            )
        console.print(table)
    return wait_stats


def cmd_bottleneck(args):
    """检测堵点命令"""
    importer = DataImporter()
    builder = PatientJourneyBuilder()
    analyzer = WaitTimeAnalyzer()
    detector = BottleneckDetector()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task1 = progress.add_task("[cyan]正在加载数据...", total=100)
        df = importer.load_all(
            access_path=args.access,
            checkin_path=args.checkin,
            scan_path=args.scan,
        )
        progress.update(task1, advance=25)

        task2 = progress.add_task("[cyan]正在构建患者动线...", total=100)
        journeys = builder.build_journey(df)
        progress.update(task2, advance=25)

        task3 = progress.add_task("[cyan]正在计算等待时间...", total=100)
        wait_stats = analyzer.calculate_wait_by_location(journeys)
        progress.update(task3, advance=25)

        task4 = progress.add_task("[cyan]正在检测堵点...", total=100)
        bottlenecks = detector.detect_systemic_bottleneck(wait_stats)
        bottleneck_report = detector.generate_bottleneck_report(bottlenecks)
        progress.update(task4, advance=25)

        output_path = args.output or "bottleneck_report.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(bottleneck_report, f, ensure_ascii=False, indent=2)

    console.print(f"[green]✓[/green] 堵点报告已生成 → [cyan]{output_path}[/cyan]")
    if args.verbose and bottlenecks:
        table = Table(title="[bold red]系统性堵点清单[/bold red]")
        table.add_column("排名", justify="right", style="magenta")
        table.add_column("地点", style="cyan")
        table.add_column("平均等待(分钟)", justify="right", style="yellow")
        table.add_column("影响患者数", justify="right", style="red")
        for i, bp in enumerate(bottlenecks[:10], 1):
            table.add_row(
                str(i),
                str(bp.get("location", "")),
                f"{bp.get('mean_wait', 0):.1f}",
                str(bp.get("patient_impact", 0))
            )
        console.print(table)
    return bottleneck_report


def cmd_report(args):
    """生成完整 HTML 报告命令"""
    importer = DataImporter()
    builder = PatientJourneyBuilder()
    analyzer = WaitTimeAnalyzer()
    detector = BottleneckDetector()
    generator = ReportGenerator()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task1 = progress.add_task("[cyan]正在加载数据...", total=100)
        df = importer.load_all(
            access_path=args.access,
            checkin_path=args.checkin,
            scan_path=args.scan,
        )
        progress.update(task1, advance=20)

        task2 = progress.add_task("[cyan]正在构建患者动线...", total=100)
        journeys = builder.build_journey(df)
        progress.update(task2, advance=20)

        task3 = progress.add_task("[cyan]正在计算等待时间...", total=100)
        wait_stats = analyzer.calculate_wait_by_location(journeys)
        progress.update(task3, advance=20)

        task4 = progress.add_task("[cyan]正在检测堵点...", total=100)
        bottlenecks = detector.detect_systemic_bottleneck(wait_stats)
        bottleneck_report = detector.generate_bottleneck_report(bottlenecks)
        progress.update(task4, advance=20)

        task5 = progress.add_task("[cyan]正在生成 HTML 报告...", total=100)
        output_path = args.output or "patient_flow_report.html"
        generator.render_full_report(journeys, wait_stats, bottleneck_report, output_path)
        progress.update(task5, advance=20)

    console.print(f"[green]✓[/green] HTML 报告已生成 → [cyan]{output_path}[/cyan]")
    if args.verbose:
        console.print(Panel.fit(
            f"[bold]报告概要[/bold]\n"
            f"患者动线数: [cyan]{len(journeys)}[/cyan]\n"
            f"统计地点数: [cyan]{len(wait_stats)}[/cyan]\n"
            f"系统性堵点: [red]{len(bottlenecks)}[/red]",
            border_style="green"
        ))


def cmd_serve(args):
    """启动 HTTP 服务器预览报告"""
    import http.server
    import socketserver
    from pathlib import Path

    report_path = args.report or "patient_flow_report.html"
    port = args.port or 8080

    if not Path(report_path).exists():
        console.print(f"[red]错误:[/red] 报告文件不存在: [cyan]{report_path}[/cyan]")
        console.print("[dim]请先运行 'patient_flow report' 生成报告[/dim]")
        sys.exit(1)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(Path(report_path).parent), **kwargs)

    with socketserver.TCPServer(("", port), Handler) as httpd:
        console.print(f"[green]✓[/green] 服务已启动 → [cyan]http://localhost:{port}/{Path(report_path).name}[/cyan]")
        console.print("[dim]按 Ctrl+C 停止服务[/dim]")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            console.print("\n[green]✓[/green] 服务已停止")


def main():
    parser = argparse.ArgumentParser(
        description="患者腕带扫码动线重构与等待时间分析系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    global_parser = argparse.ArgumentParser(add_help=False)
    global_parser.add_argument("--access", help="门禁日志 CSV 路径")
    global_parser.add_argument("--checkin", help="签到机日志 CSV 路径")
    global_parser.add_argument("--scan", help="检查室扫码日志 CSV 路径")
    global_parser.add_argument("--verbose", "-v", action="store_true", help="显示详细输出")

    # import
    p_import = subparsers.add_parser("import", parents=[global_parser], help="导入日志数据")
    p_import.add_argument("--output", "-o", help="输出文件路径 (默认: merged_data.csv)")

    # journey
    p_journey = subparsers.add_parser("journey", parents=[global_parser], help="构建患者动线")
    p_journey.add_argument("--output", "-o", help="输出文件路径 (默认: journeys.json)")

    # wait
    p_wait = subparsers.add_parser("wait", parents=[global_parser], help="计算等待时间")
    p_wait.add_argument("--output", "-o", help="输出文件路径 (默认: wait_stats.csv)")

    # bottleneck
    p_bottleneck = subparsers.add_parser("bottleneck", parents=[global_parser], help="检测堵点")
    p_bottleneck.add_argument("--output", "-o", help="输出文件路径 (默认: bottleneck_report.json)")

    # report
    p_report = subparsers.add_parser("report", parents=[global_parser], help="生成 HTML 报告")
    p_report.add_argument("--output", "-o", help="输出文件路径 (默认: patient_flow_report.html)")

    # serve
    p_serve = subparsers.add_parser("serve", help="启动 HTTP 服务器预览报告")
    p_serve.add_argument("--report", "-r", help="报告文件路径 (默认: patient_flow_report.html)")
    p_serve.add_argument("--port", "-p", type=int, help="端口号 (默认: 8080)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "import":
        cmd_import(args)
    elif args.command == "journey":
        cmd_journey(args)
    elif args.command == "wait":
        cmd_wait(args)
    elif args.command == "bottleneck":
        cmd_bottleneck(args)
    elif args.command == "report":
        cmd_report(args)
    elif args.command == "serve":
        cmd_serve(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()