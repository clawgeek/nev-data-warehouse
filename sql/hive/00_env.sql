-- ============================================================
-- 数仓公共参数与环境设置
-- 集群版本：Hadoop 3.3.4 / Hive 3.1.3 / Spark 3.2.1 / Kafka 3.0.0
-- 执行方式：hive --hivevar dt=2026-11-10 -f sql/hive/dwd/02_dwd_etl.sql
-- ============================================================
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
SET hive.exec.max.dynamic.partitions=1000;
SET hive.exec.max.dynamic.partitions.pernode=100;
SET hive.exec.parallel=true;
SET hive.strict.checks.cartesian.product=false;
SET mapreduce.job.queuename=root.nev;
-- 小文件合并，避免 DWS/ADS 层产生大量碎片
SET hive.merge.mapfiles=true;
SET hive.merge.mapredfiles=true;
SET hive.merge.size.per.task=268435456;
SET hive.merge.smallfiles.avgsize=134217728;

-- 库（分层命名：nev_ods / nev_dim / nev_dwd / nev_dws / nev_ads）
CREATE DATABASE IF NOT EXISTS nev_dw
    COMMENT '新能源汽车数仓' LOCATION '/warehouse/nev';
