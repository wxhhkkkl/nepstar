import React, { PureComponent } from "react";
import { StyleSheet, View, Text, Image } from "react-native";
import { ActionButtonsMixin } from "../../../Components/ActionButton/ActionButtonsMixin";
import SharedEventEmitter from "../../../../PublicLibs/SharedEventEmitter";
import * as App from "../../../../App";
import TimeoutTimer from "../../../Util/TimeoutTimer";
import BgMainView from "../../../Components/BgView/BgMainView";
import PublicMethods from "../../../../PublicLibs/PublicMethods";
import { deviceManager, SoundId } from "../../../../Cloud/DeviceManager";
import { Logger } from "../../../Util/LoggingUtils";
import { modeUtil } from "../../../Components/Mode/ModeUtil";

const Strings = {
  title: "检测已完成\n请在公众号查看健康报告",
  titleEN:
    "The test has been completed.Please check the health report on Kanghao Cloud APP",
  nutritionReportGuide: "关注公众号后输入并发送[营养报告]\n跳出链接后点击查看",
  desc: "感谢使用,祝您健康！",
  descEN: "Thank you for using it. I wish you good health.",
};
const Colors = {
  title: "white",
};
const Fonts = {
  title: PublicMethods.designToPixel(66),
  titleEN: PublicMethods.designToPixel(23),
  nutritionReportGuide: PublicMethods.designToPixel(32),
  desc: PublicMethods.designToPixel(42),
  descEN: PublicMethods.designToPixel(22),
};
const Images = {
  nutritionReportQR: require("../../../../img/NutritionReport_OfficialAccountQR.jpg"),
};

const LOG_TAG = "测量完成界面";
export default class SystemFinishView extends ActionButtonsMixin(
  PureComponent
) {
  constructor(props) {
    super(props);
    this.overTimer = null;
  }

  componentDidMount() {
    Logger.appendLogInfo(LOG_TAG, "进入测量完成界面 " + modeUtil.getMode());
    // 开启超时定时器
    TimeoutTimer.sharedInstance().startTimer();
    if (global.isPrint) {
      // 打印报告版本
      deviceManager.playSound(SoundId.id_print_report_finish);
    } else {
      // 公众号查看报告版本
      deviceManager.playSound(
        modeUtil.getMode() == 30 || modeUtil.getMode() == 31
          ? SoundId.id_zdd_finish
          : SoundId.id_test_report
      );
    }

    this.overTimer = setTimeout(() => {
      // 调用释放方法
      this.componentWillUnmount();
      Logger.appendLogInfo(LOG_TAG, "超时退出");

      const emitter = SharedEventEmitter.sharedEmitter().eventEmitter();
      emitter.emit(App.kSwitchToStandbyModuleEvent);
      this.overTimer = 0;
    }, 30 * 1000);
  }

  componentWillUnmount() {
    clearTimeout(this.overTimer);
  }

  render() {
    const mode = modeUtil.getMode();
    const showNutritionReportGuide = mode === 31 || mode === "31";

    // 返回按钮
    const backButton = this.renderBackButton(() => {
      // 结束超时计时
      TimeoutTimer.sharedInstance().stopTimer();
      // 调用释放方法
      this.componentWillUnmount();
      // 切换到待机模块
      Logger.appendLogInfo(LOG_TAG, "点击后退按钮");
      const emitter = SharedEventEmitter.sharedEmitter().eventEmitter();
      emitter.emit(App.kSwitchToStandbyModuleEvent);
    });
    return (
      <View style={styles.containerCSS}>
        <BgMainView />
        <View
          style={[
            styles.titleViewCSS,
            !showNutritionReportGuide && styles.defaultTitlePositionCSS,
          ]}
        >
          <Text style={styles.titleCSS}>{Strings.title}</Text>
          <Text style={styles.titleENCSS}>{Strings.titleEN}</Text>
        </View>
        {showNutritionReportGuide && (
          <View style={styles.nutritionReportViewCSS}>
            <View style={styles.nutritionReportQRFrameCSS}>
              <Image
                accessible
                accessibilityLabel="公众号二维码"
                source={Images.nutritionReportQR}
                resizeMode="contain"
                style={styles.nutritionReportQRCSS}
              />
            </View>
            <Text style={styles.nutritionReportGuideCSS}>
              {Strings.nutritionReportGuide}
            </Text>
          </View>
        )}
        <View style={styles.descViewCSS}>
          <Text style={styles.descCSS}>{Strings.desc}</Text>
          <Text style={styles.descENCSS}>{Strings.descEN}</Text>
        </View>
        {backButton}
      </View>
    );
  }
}

const styles = StyleSheet.create({
  containerCSS: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
  },
  titleViewCSS: {
    alignItems: "center",
    width: "100%",
  },
  defaultTitlePositionCSS: {
    position: "absolute",
    top: PublicMethods.designToPixel(167),
    left: 0,
  },
  titleCSS: {
    color: Colors.title,
    fontSize: Fonts.title,
    textAlign: "center",
  },
  titleENCSS: {
    color: Colors.title,
    fontSize: Fonts.titleEN,
    textAlign: "center",
  },
  nutritionReportViewCSS: {
    alignItems: "center",
    marginTop: PublicMethods.designToPixel(28),
    marginBottom: PublicMethods.designToPixel(32),
  },
  nutritionReportQRFrameCSS: {
    backgroundColor: "white",
    padding: PublicMethods.designToPixel(8),
  },
  nutritionReportQRCSS: {
    width: PublicMethods.designToPixel(258),
    height: PublicMethods.designToPixel(258),
  },
  nutritionReportGuideCSS: {
    color: Colors.title,
    fontSize: Fonts.nutritionReportGuide,
    lineHeight: PublicMethods.designToPixel(43),
    marginTop: PublicMethods.designToPixel(14),
    textAlign: "center",
  },
  descViewCSS: {
    alignItems: "center",
  },
  descCSS: {
    color: Colors.title,
    fontSize: Fonts.desc,
    textAlign: "center",
  },
  descENCSS: {
    color: Colors.title,
    fontSize: Fonts.descEN,
    textAlign: "center",
  },
});
