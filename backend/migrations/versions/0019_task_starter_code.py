"""Store public starter programs and migrate the two known cooperative packs."""
import re

from alembic import op
import sqlalchemy as sa

revision = '0019_task_starter_code'
down_revision = '0018_cooperative_practice'
branch_labels = None
depends_on = None

PACK_IDS = {
    'cooperative-2026/grade8_algorithms/' + name for name in (
        '01_kits', '02_alarms', '03_antenna', '04_energy', '05_radio',
        '06_bridge', '07_all_types', '08_shipments', '09_quotes')
} | {
    'cooperative-2026/grade10_signals/' + name for name in (
        '01_window', '02_hamming', '03_median', '04_checksum', '05_spikes',
        '06_commands', '07_units', '08_erasure', '09_two_windows',
        '10_reference_frame', '11_calibration', '12_rescue')
}
INTRO = ('Скопируйте полную программу в редактор и заполните функцию с `TODO`. '
         'Чтение и вывод уже готовы. Можно отправить и собственную полную программу.')
TEMPLATE = re.compile(r'(?m)^## Шаблон решения\n\n' + re.escape(INTRO)
                      + r'\n\n```(python|cpp)\n((?:(?!^```)[\s\S])*?)^```(?:\n\n|\n?$)')


def split_starter(statement):
    match = TEMPLATE.search(statement or '')
    if not match or 'TODO' not in match[2]:
        return None
    return statement[:match.start()] + statement[match.end():], {match[1]: match[2].rstrip() + '\n'}


def upgrade():
    op.add_column('tasks', sa.Column('starter_code', sa.JSON(), nullable=False, server_default='{}'))
    tasks = sa.table('tasks', sa.column('id'), sa.column('config_json', sa.JSON()),
                     sa.column('statement_md'), sa.column('starter_code', sa.JSON()))
    matches = sa.table('matches', sa.column('id'), sa.column('task_id'), sa.column('task_snapshot', sa.JSON()))
    connection = op.get_bind()
    known_ids = set()
    for row in connection.execute(sa.select(tasks)).mappings():
        config = row['config_json'] if isinstance(row['config_json'], dict) else {}
        if not isinstance(config.get('pack_task_id'), str) or config['pack_task_id'] not in PACK_IDS:
            continue
        known_ids.add(row['id'])
        separated = split_starter(row['statement_md'])
        if separated:
            statement, starter = separated
            connection.execute(tasks.update().where(tasks.c.id == row['id']).values(statement_md=statement, starter_code=starter))
    # Existing rounds use their own issued scaffold, never a later library version.
    for row in connection.execute(sa.select(matches)).mappings():
        snapshot = row['task_snapshot']
        if not isinstance(snapshot, dict) or snapshot.get('starter_code'):
            continue
        config = snapshot.get('config')
        if isinstance(config, dict) and 'pack_task_id' in config:
            if not isinstance(config['pack_task_id'], str) or config['pack_task_id'] not in PACK_IDS:
                continue
        elif row['task_id'] not in known_ids:
            continue
        separated = split_starter(snapshot.get('statement_md'))
        if separated:
            statement, starter = separated
            connection.execute(matches.update().where(matches.c.id == row['id']).values(
                task_snapshot={**snapshot, 'statement_md': statement, 'starter_code': starter}))


def downgrade():
    connection = op.get_bind()
    tasks = sa.table('tasks', sa.column('id'), sa.column('statement_md'), sa.column('starter_code', sa.JSON()))
    matches = sa.table('matches', sa.column('id'), sa.column('task_snapshot', sa.JSON()))
    def restore(statement, starters):
        parts = [statement.rstrip()]
        for language, code in (starters or {}).items():
            if code.strip() and code.strip() not in statement:
                parts.append(f'## Шаблон решения\n\n{INTRO}\n\n```{language}\n{code.rstrip()}\n```')
        return '\n\n'.join(parts) + '\n'
    for row in connection.execute(sa.select(tasks)).mappings():
        if row['starter_code']:
            connection.execute(tasks.update().where(tasks.c.id == row['id']).values(
                statement_md=restore(row['statement_md'], row['starter_code'])))
    for row in connection.execute(sa.select(matches)).mappings():
        snapshot = row['task_snapshot']
        if isinstance(snapshot, dict) and snapshot.get('starter_code'):
            snapshot = {**snapshot, 'statement_md': restore(snapshot['statement_md'], snapshot['starter_code'])}
            snapshot.pop('starter_code')
            connection.execute(matches.update().where(matches.c.id == row['id']).values(task_snapshot=snapshot))
    op.drop_column('tasks', 'starter_code')
