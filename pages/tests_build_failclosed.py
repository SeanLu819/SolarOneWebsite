"""构建 / 冷启动「可信度」守卫（2026-12-15，P0）。

两处缺陷是同一类：**失败时不出声**。

1. ``build.sh`` 的 ``migrate`` 是裸跑，只有 ``set -e`` 兜着。外部 DB
   （Neon/Supabase）迁移失败时构建照旧出包，运行时拿**陈旧 schema** 静默跑，
   直到第一条写入才炸，而日志又散在「内容/静态」之外的地方。现在与
   collectstatic 同款 fail-closed（``if ! … ; then exit 1; fi``）。
2. ``api/index.py`` 的冷启动探针硬编码两条**不存在**的路径去查 WhiteNoise 文件表：
   一条指向早已不存在的 legacy 图目录（真源 ``static/`` 里没有那个子目录，同名图
   只活在陈旧的 collectstatic 快照里），另一条漏了产品目录这一层（真实文件在
   ``static/images/products/<model>/`` 下）。于是**健康**部署每次冷启动都稳定打印
   ``found=False`` —— 永远红的探针比没有探针更糟。

守卫刻意避开「源码里的字符串断言自己」这种假绿：

* build.sh 这条按要求做**源码级**断言（在测试里跑一遍真实构建不现实），但断的是
  **控制流**（迁移失败必须 ``exit 1``），不是文案措辞。
* 探针这条断言**运行期文件表成员关系**与**磁盘存在性**，并且用「资源改名后探针
  跟着走」证明它真的是动态取样；把实现改回硬编码，这些断言必红。
"""
import os
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

BUILD_SH = Path(settings.BASE_DIR) / 'build.sh'
API_INDEX = Path(settings.BASE_DIR) / 'api' / 'index.py'
STATIC_DIR = Path(settings.BASE_DIR) / 'static'

# 旧实现里那两条硬编码探针（实测都不存在，见模块 docstring）。
GHOST_PROBES = (
    '/static/images/projects/gallery/shys-soccer-01.webp',
    '/static/images/products/fl4m-01.webp',
)


class BuildMigrateFailClosedTests(SimpleTestCase):
    """① ``manage.py migrate`` 失败必须中止构建，不许出包陈旧的 schema。"""

    @staticmethod
    def _command_lines():
        """build.sh 的命令行（去掉注释）。

        注释里会解释「旧的裸跑写法」为什么被改掉，命中也算数就永远守不住。
        """
        return [ln for ln in BUILD_SH.read_text(encoding='utf-8').splitlines()
                if not ln.lstrip().startswith('#')]

    def test_migrate_runs_inside_an_explicit_failure_check(self):
        lines = self._command_lines()
        idx = next(
            (i for i, ln in enumerate(lines) if 'manage.py migrate' in ln), None)
        self.assertIsNotNone(idx, 'build.sh 里找不到 `manage.py migrate`')

        cmd = lines[idx].strip()
        self.assertRegex(
            cmd,
            r'^if !\s+python manage\.py migrate --noinput',
            'migrate 不能裸跑：必须写成 `if ! python manage.py migrate --noinput; '
            'then … exit 1; fi`（与 collectstatic 一致）。外部 DB 迁移失败时若只靠 '
            '`set -e`，任何一段 `set +e` 或后续命令追加都会让陈旧 schema 出包。',
        )

        # 判定块里必须真的以非零退出 —— 只打印 ERROR 不算 fail closed。
        block = '\n'.join(lines[idx:idx + 8])
        self.assertRegex(
            block,
            r'exit\s+1',
            'migrate 的失败分支里没有 `exit 1` —— 迁移失败仍会继续构建并出包。',
        )

    def test_migrate_still_skips_the_ephemeral_tmp_sqlite_branch(self):
        """保留既有语义：/tmp sqlite（无状态 seed 模式）不跑 migrate。"""
        text = BUILD_SH.read_text(encoding='utf-8')
        self.assertRegex(
            text,
            r'if \[ -n "\$DATABASE_URL" \] && '
            r'\[\[ "\$DATABASE_URL" != \*"/tmp/"\* \]\]',
            '外部 DB 的判定条件被改动：空 DATABASE_URL 或指向 /tmp 的无状态 seed '
            '模式必须继续跳过 migrate（否则冷启动会去迁移一张临时库）。',
        )

    def test_the_migrate_guard_survives_a_runtime_check(self):
        """行为级：把 build.sh 里那段 migrate 判定抽出来，用假 python 跑一遍。

        断言的是「迁移命令退出 1 ⇒ 整段退出 1」这条因果关系，而不是源码里有没有
        某几个字符。抽不到判定块时跳过（源码级守卫仍然覆盖着）。
        """
        import shutil
        import subprocess
        import tempfile

        bash = shutil.which('bash')
        if not bash:
            self.skipTest('bash not installed — Windows dev box; Linux/CI runs it')

        text = BUILD_SH.read_text(encoding='utf-8')
        lines = text.splitlines()
        start = next(
            (i for i, ln in enumerate(lines)
             if ln.startswith('if [ -n "$DATABASE_URL" ]')), None)
        if start is None:
            self.skipTest('找不到 external-DB 判定块（源码级守卫已覆盖）')
        end = next(
            (i for i in range(start, len(lines)) if lines[i] == 'fi'), None)
        if end is None:
            self.skipTest('判定块结构变了，跳过抽片段的行为验证')
        snippet = '\n'.join(lines[start:end + 1])

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stub_dir = tmp_path / 'bin'
            stub_dir.mkdir()
            stub = stub_dir / 'python'
            # 假 python：migrate 退出 1，其余（若有）退出 0。
            stub.write_text(
                '#!/bin/sh\n'
                'case "$*" in\n'
                '  *migrate*) exit 1 ;;\n'
                '  *) exit 0 ;;\n'
                'esac\n', encoding='utf-8', newline='\n')
            os.chmod(stub, 0o755)
            script = tmp_path / 'probe.sh'
            script.write_text(snippet + '\n', encoding='utf-8', newline='\n')
            env = dict(os.environ)
            env['DATABASE_URL'] = 'postgres://user:pw@db.example/app'
            env['PATH'] = str(stub_dir) + os.pathsep + env.get('PATH', '')
            proc = subprocess.run(
                [bash, str(script)], capture_output=True, text=True,
                encoding='utf-8', errors='replace', env=env)
        self.assertNotEqual(
            proc.returncode, 0,
            '外部 DB 的 migrate 失败后，build.sh 的判定块仍以 0 退出 —— '
            '构建会带着陈旧 schema 出包。输出：%s' % proc.stdout[-400:])
        self.assertNotIn('migrate OK', proc.stdout,
                         '迁移失败却打印了成功标记')


class ColdStartStaticProbeTests(TestCase):
    """② 冷启动探针必须指向真实存在的静态文件，且随资源改名自动跟随。"""

    def test_probe_keys_are_members_of_the_live_file_map(self):
        from api.index import _probe_static_files

        # 一份「健康」的文件表：既有 css 也有图，另有不该被取样的其它类别。
        fake_files = dict.fromkeys([
            '/static/css/base.0123456789ab.css',
            '/static/images/products/fl4m/fl4m-01.abcdef123456.webp',
            '/static/fonts/inter-var.woff2',
        ])
        probes = _probe_static_files(fake_files)

        self.assertEqual(
            len(probes), 2,
            '应各取一个 css 与一个 images 探针，实际：%r' % (probes,))
        for key in probes:
            self.assertIn(
                key, fake_files,
                '探针 %r 不在运行期文件表里 —— 这会把健康部署显示成异常'
                '（旧实现就是这么稳定打印 found=False 的）。' % key)

    def test_an_empty_file_map_yields_no_fake_probes(self):
        from api.index import _probe_static_files

        self.assertEqual(
            _probe_static_files({}), [],
            '文件表为空时必须返回空（走 WARNING），不许编出两条 found=False。')

    def test_precompressed_variants_are_not_used_as_probes(self):
        """``.gz``/``.br`` 不是浏览器直接请求的 URL，别拿它们当探针。"""
        from api.index import _probe_static_files

        probes = _probe_static_files(dict.fromkeys([
            '/static/css/base.0123456789ab.css.gz',
            '/static/css/base.0123456789ab.css',
        ]))
        self.assertEqual(
            probes, ['/static/css/base.0123456789ab.css'],
            '探针取到了预压缩变体（日志里会显示成一条像坏掉的 .gz 路径）。')

    def test_probe_follows_a_renamed_asset(self):
        """资源改名后探针必须跟着走 —— 证明取样是动态的，不是硬编码。"""
        from api.index import _probe_static_files

        self.assertEqual(
            _probe_static_files({'/static/css/renamed.a1b2c3d4e5f6.css': None}),
            ['/static/css/renamed.a1b2c3d4e5f6.css'],
            '探针没有跟随改名后的资源 —— 说明取样仍是硬编码路径。')

    def test_sampled_probes_point_at_files_that_really_exist(self):
        """用真实 ``static/`` 树喂取样器，取到的 key 必须落在磁盘上。"""
        from api.index import _probe_static_files

        real_map = {
            '/static/' + p.relative_to(STATIC_DIR).as_posix(): None
            for p in STATIC_DIR.rglob('*') if p.is_file()
        }
        probes = _probe_static_files(real_map)
        self.assertEqual(
            len(probes), 2,
            '真实 static/ 树里 css 与 images 两类应各取到一条，实际：%r —— '
            '用例会空跑，先确认 static/ 没被清空。' % (probes,))
        for key in probes:
            rel = key[len('/static/'):]
            self.assertTrue(
                (STATIC_DIR / rel).exists(),
                '探针 %r 在 static/ 下不存在（磁盘 404）。' % key)

    def test_the_probes_used_at_boot_come_from_the_real_file_map(self):
        """模块导入时算出的 ``_probes`` 必须全都属于真实文件表。"""
        import api.index as idx

        files = getattr(idx.application, 'files', {})
        if not files:
            self.skipTest('本地没有可枚举的静态文件（staticfiles/ 与 static/ 都缺）')
        self.assertTrue(
            idx._probes,
            '文件表非空却一条探针都没取到 —— 冷启动日志失去意义。')
        for key in idx._probes:
            self.assertIn(
                key, files,
                '冷启动探针 %r 不属于 WhiteNoise 文件表（会打印 found=False）。' % key)

    def test_no_hardcoded_ghost_probe_paths_remain(self):
        """旧的幽灵路径不许再出现在实现里（它们至今不在磁盘上）。"""
        text = API_INDEX.read_text(encoding='utf-8')
        for ghost in GHOST_PROBES:
            self.assertFalse(
                ghost in text,
                'api/index.py 又在硬编码探针路径 %r —— 它在 static/ 下根本不存在，'
                '健康部署会被显示成异常。' % ghost)

    def test_the_ghost_paths_are_still_missing_on_disk(self):
        """前提校验：这两条确实不存在（否则上面的守卫就是空守）。"""
        for ghost in GHOST_PROBES:
            rel = ghost[len('/static/'):]
            self.assertFalse(
                (STATIC_DIR / rel).exists(),
                '%r 现在真的存在了 —— 请核对冷启动探针的取样方式。' % ghost)
