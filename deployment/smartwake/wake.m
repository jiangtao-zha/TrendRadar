#import <Foundation/Foundation.h>
#import <IOKit/ps/IOPowerSources.h>
#import <IOKit/ps/IOPSKeys.h>
#import <IOKit/pwr_mgt/IOPMLib.h>
#import <IOKit/pwr_mgt/IOPM.h>
#include <sys/file.h>
#include <unistd.h>
#define OWNER @WAKE_LABEL
#define PLAN "/Library/PrivilegedHelperTools/" WAKE_LABEL "/plan"
static IOPMAssertionID hold;
static BOOL plugged(void) {
 CFTypeRef info=IOPSCopyPowerSourcesInfo();
 if(!info)return NO;
 CFStringRef source=IOPSGetProvidingPowerSourceType(info);
 BOOL ac=source && CFEqual(source,CFSTR(kIOPSACPowerValue));
 CFRelease(info); return ac;
}
static NSString *readPlan(void){
 int fd=open(PLAN,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
 if(fd<0)return @"";
 char b[128]; ssize_t n=-1;
 if(!flock(fd,LOCK_SH|LOCK_NB))n=read(fd,b,sizeof b);
 close(fd);
 if(n<0)return nil;
 if(!n||n>=sizeof b)return @"";
 return [[NSString alloc]initWithBytes:b length:n encoding:NSASCIIStringEncoding]?:@"";
}
static NSSet *targets(NSString *plan,NSDate *now,BOOL *active){
 NSMutableSet *dates=[NSMutableSet set]; *active=NO;
 NSArray *parts=[plan componentsSeparatedByString:@" "];
 if(parts.count>14||parts.count<2)return dates;
 for(NSString *p in parts)if(!p.length||p.length>4||[p rangeOfCharacterFromSet:[[NSCharacterSet decimalDigitCharacterSet] invertedSet]].location!=NSNotFound||p.intValue>1439)return dates;
 int lead=[parts[0] intValue];
 if(lead<1||lead>15)return dates;
 NSCalendar *cal=NSCalendar.currentCalendar;
 NSDate *base=[cal startOfDayForDate:now];
 for(NSUInteger i=1;i<parts.count;i++){
  int minute=[parts[i] intValue];
  for(int j=-1;j<=2;j++){
   NSDate *day=[cal dateByAddingUnit:NSCalendarUnitDay value:j toDate:base options:0];
   NSDate *task=[cal dateBySettingHour:minute/60 minute:minute%60 second:0 ofDate:day options:0];
   NSTimeInterval delta=[task timeIntervalSinceDate:now];
   if(delta>=-90 && delta<=lead*60+35)*active=YES;
   if(delta>lead*60+5){[dates addObject:[task dateByAddingTimeInterval:-lead*60]];break;}
  }
 }
 return dates;
}
static int syncPlan(BOOL clear,BOOL dry){
 BOOL active=NO,ac=plugged();
 NSString *plan=clear?@"":readPlan();
 if(!plan)return 1;
 NSSet *want=targets(ac||dry?plan:@"",[NSDate date],&active);
 if(dry){NSLog(@"AC=%d active=%d dates=%@",ac,active,want);return 0;}
 if(active&&!hold)IOPMAssertionCreateWithName(kIOPMAssertionTypePreventUserIdleSystemSleep,kIOPMAssertionLevelOn,CFSTR("TrendRadar scheduled task"),&hold);
 if(!active&&hold){IOPMAssertionRelease(hold);hold=0;}
 NSMutableSet *missing=[want mutableCopy];
 NSArray *events=CFBridgingRelease(IOPMCopyScheduledPowerEvents());
 int failed=0;
 for(NSDictionary *event in events){
  if(![event[@"scheduledby"] isEqual:OWNER]||![event[@"eventtype"] isEqual:@"wake"])continue;
  NSDate *date=event[@"time"];
  if(![date isKindOfClass:NSDate.class])continue;
  if([want containsObject:date])[missing removeObject:date];
  else if([date timeIntervalSinceNow]>0 && IOPMCancelScheduledPowerEvent((__bridge CFDateRef)date,(__bridge CFStringRef)OWNER,CFSTR("wake")))failed++;
 }
 for(NSDate *date in missing)
  if(IOPMSchedulePowerEvent((__bridge CFDateRef)date,(__bridge CFStringRef)OWNER,CFSTR("wake")))failed++;
 return failed;
}
static void changed(void *unused){@autoreleasepool{syncPlan(NO,NO);}}
int main(int argc,char **argv){@autoreleasepool{
 if(argc==2&&!strcmp(argv[1],"test")){
  NSDate *now=[NSCalendar.currentCalendar startOfDayForDate:NSDate.date];BOOL a;
  NSCAssert([targets(@"5 480 510 1200",now,&a) count]==3&&!a,@"count");
  NSCAssert([targets(@"5 2",now,&a) count]==1&&a,@"midnight");
  NSCAssert([targets(@"5 480",[now dateByAddingTimeInterval:28500],&a) count]==1&&a,@"active");
  NSCAssert(![targets(@"0 480",now,&a) count]&&!a,@"invalid");
  NSCAssert(![targets(@"",now,&a) count]&&!a,@"disabled");
  printf("OK AC=%d\n",plugged());return 0;
 }
 if(argc==2)return syncPlan(!strcmp(argv[1],"clear"),strcmp(argv[1],"clear")!=0);
 CFRunLoopSourceRef ps=IOPSNotificationCreateRunLoopSource(changed,NULL);
 if(ps)CFRunLoopAddSource(CFRunLoopGetCurrent(),ps,kCFRunLoopDefaultMode);
 changed(NULL);
 [NSTimer scheduledTimerWithTimeInterval:20 repeats:YES block:^(NSTimer *t){changed(NULL);}];
 CFRunLoopRun();return 0;
}}
